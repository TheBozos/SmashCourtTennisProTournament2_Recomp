// What sct2-headless and sct2 share: the port's install, the generated code, the overlays and the IOP modules.
#pragma once

#include "sct2_audio.h"
#include "sct2_functions.h"
#include "sct2_overlays.h"

#include "bozo/ee/dispatcher.h"
#include "bozo/host/free_host.h"
#include "bozo/port.h"

#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <string>
#include <vector>

namespace sct2
{
    constexpr uint64_t kFramePeriodCycles = bozo::port::kEeClockHz * 1001u / 60000u;

    // The main program's externals and the overlays' own overrides.
    inline const std::vector<BozoExternalEntry> &externals()
    {
        static const std::vector<BozoExternalEntry> all = [] {
            std::vector<BozoExternalEntry> v(sct2_external_table, sct2_external_table + sct2_external_count);
            overlays::overrides(v);
            return v;
        }();
        return all;
    }

    inline bool installPort(const char *program, bozo::port::Registry &registry)
    {
        bozo::port::port()->install(registry);
        const std::vector<uint32_t> missing = bozo::port::undeclared(registry, externals().data(), externals().size());
        if (missing.empty())
            return true;
        std::fprintf(stderr, "%s: %zu registered overrides are not externals of the generated code (regenerate):", program,
                     missing.size());
        for (uint32_t a : missing)
            std::fprintf(stderr, " 0x%x", a);
        std::fprintf(stderr, "\n");
        return false;
    }

    inline bool setUp(const char *program, bozo::host::FreeHost &host, bozo::ee::Dispatcher &d, bozo::port::Registry &registry)
    {
        d.setFunctions(sct2_function_table, sct2_function_count, sct2_resume_table, sct2_resume_count);
        std::string error;
        if (!host.setUp(d, externals().data(), externals().size(), &registry, error))
        {
            std::fprintf(stderr, "%s: %s\n", program, error.c_str());
            return false;
        }
        overlays::attach(d.runtime());
        audio::attach(host.libraries());
        return true;
    }

    // SCT2_SYMBOL_MAP, else sct2_symbols.txt beside the program, else the build's own map.
    inline void useSymbolMap(bozo::host::FreeOptions &options, const char *program)
    {
        namespace fs = std::filesystem;
        std::error_code ec;
        const fs::path beside = fs::path(program).parent_path() / "sct2_symbols.txt";
        if (const char *env = std::getenv("SCT2_SYMBOL_MAP"); env && *env)
            options.symbolMap = env;
        else if (fs::is_regular_file(beside, ec))
            options.symbolMap = beside.string();
    }

    // The disc image: SCT2_ISO, else the one .iso beside the ELF.
    inline std::string findDiscImage(const std::string &elf)
    {
        if (const char *env = std::getenv("SCT2_ISO"))
            return env;
        std::error_code ec;
        std::string found;
        for (const auto &entry : std::filesystem::directory_iterator(std::filesystem::path(elf).parent_path(), ec))
            if (entry.path().extension() == ".iso")
            {
                if (!found.empty())
                    return {};
                found = entry.path().string();
            }
        return found;
    }
}
