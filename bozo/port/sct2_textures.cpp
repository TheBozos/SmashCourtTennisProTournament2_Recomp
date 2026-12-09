#include "sct2_textures.h"

#include "sct2_gs_layout.h"

#include <algorithm>
#include <bitset>
#include <cstdio>
#include <cstring>
#include <set>
#include <unordered_map>
#include <vector>

namespace sct2::textures
{
    namespace
    {
        constexpr uint32_t kWords = 1u << 20;
        constexpr uint32_t kPageWords = 2048;

        std::vector<uint32_t> g_memory(kWords);
        std::vector<uint32_t> g_generation(kWords / kPageWords);
        uint64_t g_version = 0;
        uint64_t g_changes = 0;

        struct Cached
        {
            std::shared_ptr<bozo::render::Texture> texture;
            std::vector<std::pair<uint32_t, uint32_t>> pages;
            uint64_t checked = 0;
            // Earlier decodes and the hash of the pages they read: a texture the game uploads again where others were in
            // between is the same image when those pages hold the same words.
            std::vector<std::pair<uint64_t, std::shared_ptr<bozo::render::Texture>>> seen;
        };
        constexpr size_t kSeen = 4;
        std::unordered_map<uint64_t, Cached> g_cache;
        uint64_t g_lastKey = 0;
        Cached *g_last = nullptr;

        using Pages = std::bitset<kWords / kPageWords>;

        void touch(uint32_t word, Pages &pages) { pages.set((word & (kWords - 1)) / kPageWords); }

        void writeWord(uint32_t word, uint32_t value, uint32_t mask, Pages &changed)
        {
            uint32_t &w = g_memory[word & (kWords - 1)];
            const uint32_t next = (w & ~mask) | (value & mask);
            if (next != w)
            {
                w = next;
                touch(word, changed);
            }
        }

        uint32_t readWord(uint32_t word) { return g_memory[word & (kWords - 1)]; }

        uint64_t hashPages(const std::vector<std::pair<uint32_t, uint32_t>> &pages)
        {
            uint64_t h[4] = {0x9E3779B97F4A7C15ull, 0xC2B2AE3D27D4EB4Full, 0x165667B19E3779F9ull, 0x27D4EB2F165667C5ull};
            for (auto [page, generation] : pages)
            {
                const uint32_t *w = g_memory.data() + size_t(page) * kPageWords;
                for (uint32_t k = 0; k < kPageWords; k += 8)
                    for (int lane = 0; lane < 4; ++lane)
                    {
                        const uint64_t v = uint64_t(w[k + 2 * lane]) | uint64_t(w[k + 2 * lane + 1]) << 32;
                        h[lane] = (h[lane] ^ v) * 0x100000001B3ull;
                        h[lane] ^= h[lane] >> 29;
                    }
                h[0] ^= page;
            }
            return h[0] ^ (h[1] * 3) ^ (h[2] * 5) ^ (h[3] * 7);
        }

        uint32_t bitsOf(uint32_t psm)
        {
            switch (psm)
            {
            case gs::kCt32: return 32;
            case gs::kCt24: return 24;
            case gs::kT8: case gs::kT8h: return 8;
            case gs::kT4: case gs::kT4hl: case gs::kT4hh: return 4;
            default: return 0;
            }
        }
    }

    namespace
    {
        // Where each pixel of an upload goes (word, byte or nibble index, as its format addresses GS memory), for the
        // rectangles the game uploads again and again.
        template <uint32_t psm>
        uint32_t placeOf(uint32_t dbp, uint32_t dbw, uint32_t px, uint32_t py)
        {
            if constexpr (psm == gs::kT8)
                return gs::byteT8(dbp, dbw, px, py);
            else if constexpr (psm == gs::kT4)
                return gs::nibbleT4(dbp, dbw, px, py);
            else
                return gs::wordCt32(dbp, dbw, px, py);
        }
        struct Places
        {
            uint32_t dbp, dbw, psm, dx, dy, w;
            size_t count;
            std::vector<uint32_t> at;
        };
        std::unordered_map<uint64_t, Places> g_places;
        constexpr size_t kPlaces = 512;

        // The first `count` pixels of a `w`-wide image in `psm`, row by row from (dx, dy), into GS memory.
        template <uint32_t psm>
        void store(uint32_t dbp, uint32_t dbw, uint32_t dx, uint32_t dy, uint32_t w, size_t count, const uint8_t *data,
                   Pages &pages)
        {
            const uint64_t key = (uint64_t(dbp) | uint64_t(dbw) << 14 | uint64_t(psm) << 20 | uint64_t(dx) << 26 |
                                  uint64_t(dy) << 37 | uint64_t(w) << 48) ^ uint64_t(count) * 0x9E3779B97F4A7C15ull;
            auto found = g_places.find(key);
            const auto same = [&](const Places &p) {
                return p.dbp == dbp && p.dbw == dbw && p.psm == psm && p.dx == dx && p.dy == dy && p.w == w && p.count == count;
            };
            if (found == g_places.end() || !same(found->second))
            {
                if (g_places.size() >= kPlaces)
                    g_places.clear();
                Places places{dbp, dbw, psm, dx, dy, w, count, std::vector<uint32_t>(count)};
                size_t i = 0;
                for (uint32_t y = 0; i < count; ++y)
                    for (uint32_t x = 0; x < w && i < count; ++x, ++i)
                        places.at[i] = placeOf<psm>(dbp, dbw, dx + x, dy + y);
                found = g_places.insert_or_assign(key, std::move(places)).first;
            }
            const uint32_t *at = found->second.at.data();
            for (size_t i = 0; i < count; ++i)
            {
                if constexpr (psm == gs::kCt32)
                {
                    uint32_t v;
                    std::memcpy(&v, data + 4 * i, 4);
                    writeWord(at[i], v, ~0u, pages);
                }
                else if constexpr (psm == gs::kCt24)
                {
                    const uint8_t *b = data + 3 * i;
                    writeWord(at[i], b[0] | b[1] << 8 | b[2] << 16, 0xFFFFFFu, pages);
                }
                else if constexpr (psm == gs::kT8h)
                    writeWord(at[i], uint32_t(data[i]) << 24, 0xFF000000u, pages);
                else if constexpr (psm == gs::kT8)
                    writeWord(at[i] >> 2, uint32_t(data[i]) << (8 * (at[i] & 3)), 0xFFu << (8 * (at[i] & 3)), pages);
                else
                {
                    const uint32_t v = (data[i >> 1] >> ((i & 1) * 4)) & 0xF;
                    if constexpr (psm == gs::kT4hl)
                        writeWord(at[i], v << 24, 0x0F000000u, pages);
                    else if constexpr (psm == gs::kT4hh)
                        writeWord(at[i], v << 28, 0xF0000000u, pages);
                    else
                        writeWord(at[i] >> 3, v << (4 * (at[i] & 7)), 0xFu << (4 * (at[i] & 7)), pages);
                }
            }
        }
    }

    void upload(uint64_t bitbltbuf, uint64_t trxpos, uint64_t trxreg, const uint8_t *data, size_t bytes)
    {
        const uint32_t dbp = (bitbltbuf >> 32) & 0x3FFF, dbw = (bitbltbuf >> 48) & 0x3F, psm = (bitbltbuf >> 56) & 0x3F;
        const uint32_t dx = (trxpos >> 32) & 0x7FF, dy = (trxpos >> 48) & 0x7FF;
        const uint32_t w = trxreg & 0xFFF, h = (trxreg >> 32) & 0xFFF;
        const uint32_t bits = bitsOf(psm);
        if (!bits)
        {
            static std::set<uint32_t> told;
            if (told.insert(psm).second)
                std::fprintf(stderr, "[sct2:textures] upload format 0x%x is not decoded\n", psm);
            return;
        }
        Pages pages;
        const size_t count = std::min(size_t(w) * h, bytes * 8 / bits);
        switch (psm)
        {
        case gs::kCt32: store<gs::kCt32>(dbp, dbw, dx, dy, w, count, data, pages); break;
        case gs::kCt24: store<gs::kCt24>(dbp, dbw, dx, dy, w, count, data, pages); break;
        case gs::kT8h: store<gs::kT8h>(dbp, dbw, dx, dy, w, count, data, pages); break;
        case gs::kT4hl: store<gs::kT4hl>(dbp, dbw, dx, dy, w, count, data, pages); break;
        case gs::kT4hh: store<gs::kT4hh>(dbp, dbw, dx, dy, w, count, data, pages); break;
        case gs::kT8: store<gs::kT8>(dbp, dbw, dx, dy, w, count, data, pages); break;
        case gs::kT4: store<gs::kT4>(dbp, dbw, dx, dy, w, count, data, pages); break;
        }
        if (pages.any())
            ++g_changes;
        for (size_t p = 0; p < pages.size(); ++p)
            if (pages[p])
                ++g_generation[p];
    }

    uint64_t changes() { return g_changes; }

    std::shared_ptr<const bozo::render::Texture> texture(uint64_t tex0, uint64_t texa)
    {
        const uint32_t tbp = tex0 & 0x3FFF, tbw = (tex0 >> 14) & 0x3F, psm = (tex0 >> 20) & 0x3F;
        const uint32_t tw = 1u << std::min<uint32_t>((tex0 >> 26) & 0xF, 10), th = 1u << std::min<uint32_t>((tex0 >> 30) & 0xF, 10);
        const uint32_t cbp = (tex0 >> 37) & 0x3FFF, cpsm = (tex0 >> 51) & 0xF, csm = (tex0 >> 55) & 1;
        if (!bitsOf(psm) || (bitsOf(psm) <= 8 && cpsm != gs::kCt32))
        {
            static std::set<uint64_t> told;
            if (told.insert(psm | (uint64_t(cpsm) << 8)).second)
                std::fprintf(stderr, "[sct2:textures] texture format 0x%x (palette 0x%x) is not decoded\n", psm, cpsm);
            return nullptr;
        }
        const uint64_t key = (tex0 & 0x1FFFFFFFFFFFFFFFull) ^ (psm == gs::kCt24 ? texa * 0x9E3779B97F4A7C15ull : 0);
        if (g_last && g_lastKey == key && g_last->checked == g_changes)
            return g_last->texture;
        auto found = g_cache.find(key);
        if (found != g_cache.end())
        {
            Cached &c = found->second;
            bool fresh = c.checked == g_changes;
            if (!fresh)
            {
                fresh = true;
                for (auto [page, generation] : c.pages)
                    fresh = fresh && g_generation[page] == generation;
            }
            if (!fresh)
            {
                const uint64_t hash = hashPages(c.pages);
                for (auto &[h, texture] : c.seen)
                    if (h == hash)
                    {
                        c.texture = texture;
                        for (auto &[page, generation] : c.pages)
                            generation = g_generation[page];
                        fresh = true;
                        break;
                    }
            }
            if (fresh)
            {
                c.checked = g_changes;
                g_lastKey = key;
                g_last = &c;
                return c.texture;
            }
        }
        auto t = std::make_shared<bozo::render::Texture>();
        t->width = tw;
        t->height = th;
        t->rgba.resize(size_t(tw) * th);
        t->key = key;
        t->version = ++g_version;
        t->asset = true;
        Pages pages;
        uint32_t palette[256] = {};
        if (bitsOf(psm) <= 8)
        {
            const uint32_t entries = bitsOf(psm) == 4 ? 16 : 256;
            for (uint32_t i = 0; i < entries; ++i)
            {
                uint32_t x = i & 7, y = i >> 3;
                if (entries == 256 && csm == 0)
                    bozo::render::csm1Position(i, x, y);
                const uint32_t a = gs::wordCt32(cbp, 1, x, y);
                touch(a, pages);
                palette[i] = readWord(a);
            }
        }
        const uint32_t ta0 = texa & 0xFF, aem = (texa >> 15) & 1;
        for (uint32_t y = 0; y < th; ++y)
            for (uint32_t x = 0; x < tw; ++x)
            {
                uint32_t out = 0;
                switch (psm)
                {
                case gs::kCt32: { const uint32_t a = gs::wordCt32(tbp, tbw, x, y); touch(a, pages); out = readWord(a); break; }
                case gs::kCt24:
                {
                    const uint32_t a = gs::wordCt32(tbp, tbw, x, y);
                    touch(a, pages);
                    const uint32_t rgb = readWord(a) & 0xFFFFFF;
                    out = rgb | (aem && !rgb ? 0 : ta0 << 24);
                    break;
                }
                case gs::kT8h: { const uint32_t a = gs::wordCt32(tbp, tbw, x, y); touch(a, pages); out = palette[readWord(a) >> 24]; break; }
                case gs::kT4hl: { const uint32_t a = gs::wordCt32(tbp, tbw, x, y); touch(a, pages); out = palette[(readWord(a) >> 24) & 0xF]; break; }
                case gs::kT4hh: { const uint32_t a = gs::wordCt32(tbp, tbw, x, y); touch(a, pages); out = palette[readWord(a) >> 28]; break; }
                case gs::kT8:
                {
                    const uint32_t b = gs::byteT8(tbp, tbw, x, y);
                    touch(b >> 2, pages);
                    out = palette[(readWord(b >> 2) >> (8 * (b & 3))) & 0xFF];
                    break;
                }
                case gs::kT4:
                {
                    const uint32_t n = gs::nibbleT4(tbp, tbw, x, y);
                    touch(n >> 3, pages);
                    out = palette[(readWord(n >> 3) >> (4 * (n & 7))) & 0xF];
                    break;
                }
                }
                t->rgba[size_t(y) * tw + x] = out;
            }
        Cached c;
        c.texture = t;
        for (uint32_t p = 0; p < pages.size(); ++p)
            if (pages[p])
                c.pages.emplace_back(p, g_generation[p]);
        t->pages = c.pages;
        c.checked = g_changes;
        if (found != g_cache.end())
            c.seen = std::move(found->second.seen);
        if (c.seen.size() == kSeen)
            c.seen.erase(c.seen.begin());
        c.seen.emplace_back(hashPages(c.pages), t);
        Cached &stored = g_cache[key] = std::move(c);
        g_lastKey = key;
        g_last = &stored;
        return t;
    }
}
