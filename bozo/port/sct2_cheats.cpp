// Cheats, switched while playing from the Cheats tab of the settings window (F2); the environment gives their values at
// launch (SCT2_POINTS_TO, SCT2_SHORT_MATCH). Off by default, never in the game's save.
//
// What the game keeps, from its own code (the match code is the overlay ovl_21381a, loaded at 0x46EA80):
// - The score at 0x5750E0: each side's games in each of five sets (u16, the 1P side's at + 0x0, the 2P side's at + 0xA),
//   then the points of the game being played (u16 at + 0x14, side 0 the 1P side), the set being played (u16 at
//   0x575106). A match's start clears it (0x17FA5C).
// - The point's award, 0x478CC0 (a0: the side that won it): it keeps the side at 0x57510E and 0x478D28 counts the point,
//   the game, the set and the match from it.
// - The match's length, set before it starts: its sets at 0x20C963 and the games of a set at 0x20C964 (bytes).
#include "sct2_cheats.h"

#include "bozo/port.h"
#include "bozo/runtime.h"

#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cstring>

void ovl_21381a_func_0x478cc0(uint8_t *rdram, R5900Context *ctx, Runtime *rt);

namespace sct2::cheats
{
    namespace
    {
        // bozo:module kAwardPoint ovl_21381a
        constexpr uint32_t kAwardPoint = 0x00478CC0u;
        constexpr uint32_t kScore = 0x005750E0u, kScoreBytes = 0x18u, kSideGames = 0xAu, kPoints = 0x14u;
        constexpr uint32_t kSet = 0x00575106u, kSets = 5u;
        constexpr uint32_t kMatchSets = 0x0020C963u, kSetGames = 0x0020C964u;

        std::atomic<uint32_t> g_pointsTo{0u};
        std::atomic<bool> g_shortMatch{false};
        std::atomic<bool> g_inMatch{false};
        std::atomic<uint32_t> g_points[kSides] = {0u, 0u}, g_games[kSides] = {0u, 0u}, g_set{0u};
        bool g_log = false;

        template <typename T>
        T get(const uint8_t *rdram, uint32_t address)
        {
            T v;
            std::memcpy(&v, rdram + (address & 0x1FFFFFFu), sizeof(T));
            return v;
        }
        template <typename T>
        void put(uint8_t *rdram, uint32_t address, T v)
        {
            std::memcpy(rdram + (address & 0x1FFFFFFu), &v, sizeof(T));
        }

        bool matchLoaded(Runtime *rt) { return rt->functions.generated(kAwardPoint) == &ovl_21381a_func_0x478cc0; }

        void awardPoint(uint8_t *rdram, R5900Context *ctx, Runtime *rt)
        {
            const RecompiledFunction resident = rt->functions.generated(kAwardPoint);
            if (resident == &ovl_21381a_func_0x478cc0)
            {
                const uint32_t won = getRegU32(ctx, 4) & 0xFFu;
                const uint32_t to = g_pointsTo.load(std::memory_order_relaxed);
                if (to >= 1 && to <= kSides)
                    setRegU32(ctx, 4, to - 1);
                if (g_log)
                    std::fprintf(stderr, "[sct2:cheats] point won by %uP, given to %uP\n", won + 1, getRegU32(ctx, 4) + 1);
            }
            if (resident)
                resident(rdram, ctx, rt);
            else
                ctx->pc = getRegU32(ctx, 31);
        }

        bool envOn(const char *name)
        {
            const char *value = std::getenv(name);
            return value && *value && *value != '0';
        }
    }

    uint32_t pointsTo() { return g_pointsTo.load(std::memory_order_relaxed); }
    void setPointsTo(uint32_t side) { g_pointsTo.store(side <= kSides ? side : 0u, std::memory_order_relaxed); }
    bool shortMatch() { return g_shortMatch.load(std::memory_order_relaxed); }
    void setShortMatch(bool on) { g_shortMatch.store(on, std::memory_order_relaxed); }
    bool inMatch() { return g_inMatch.load(std::memory_order_relaxed); }
    uint32_t points(uint32_t side) { return g_points[side].load(std::memory_order_relaxed); }
    uint32_t games(uint32_t side) { return g_games[side].load(std::memory_order_relaxed); }
    uint32_t set() { return g_set.load(std::memory_order_relaxed); }

    void frame(uint8_t *rdram, Runtime *rt)
    {
        const bool match = matchLoaded(rt);
        g_inMatch.store(match, std::memory_order_relaxed);
        if (!match)
            return;
        const uint32_t set = get<uint16_t>(rdram, kSet);
        g_set.store(set, std::memory_order_relaxed);
        for (uint32_t side = 0; side < kSides; ++side)
        {
            g_points[side].store(get<uint16_t>(rdram, kScore + kPoints + side * 2), std::memory_order_relaxed);
            g_games[side].store(set < kSets ? get<uint16_t>(rdram, kScore + side * kSideGames + set * 2) : 0u,
                                std::memory_order_relaxed);
        }
        if (!g_shortMatch.load(std::memory_order_relaxed) || set != 0)
            return;
        uint8_t score[kScoreBytes];
        std::memcpy(score, rdram + kScore, kScoreBytes);
        static const uint8_t kBlank[kScoreBytes] = {};
        if (std::memcmp(score, kBlank, kScoreBytes) != 0)
            return;
        if (get<uint8_t>(rdram, kMatchSets) != 1u || get<uint8_t>(rdram, kSetGames) != 1u)
        {
            if (g_log)
                std::fprintf(stderr, "[sct2:cheats] match of %u sets of %u games played as one set of one game\n",
                             get<uint8_t>(rdram, kMatchSets), get<uint8_t>(rdram, kSetGames));
            put<uint8_t>(rdram, kMatchSets, 1u);
            put<uint8_t>(rdram, kSetGames, 1u);
        }
    }

    void install(bozo::port::Registry &runtime)
    {
        if (const char *to = std::getenv("SCT2_POINTS_TO"); to && (*to == '1' || *to == '2') && !to[1])
            g_pointsTo.store(static_cast<uint32_t>(*to - '0'));
        g_shortMatch.store(envOn("SCT2_SHORT_MATCH"));
        g_log = envOn("SCT2_CHEATS_LOG");
        runtime.registerFunction(kAwardPoint, &awardPoint);
    }
}
