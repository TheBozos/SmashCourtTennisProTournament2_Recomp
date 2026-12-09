#pragma once

#include "bozo/context.h"

#include <cstdint>

namespace bozo::port
{
    class Registry;
}

// Cheats (sct2_cheats.cpp): read on the game's thread, set from any thread (the settings window's Cheats tab).
namespace sct2::cheats
{
    constexpr uint32_t kSides = 2;

    // Who every point goes to: 0 as played, 1 the 1P side, 2 the 2P side.
    uint32_t pointsTo();
    void setPointsTo(uint32_t side);
    // A match not yet started is played as one set of one game.
    bool shortMatch();
    void setShortMatch(bool on);

    // For the tab: whether a match is being played (its code loaded), and its score as the game keeps it.
    bool inMatch();
    uint32_t points(uint32_t side);
    uint32_t games(uint32_t side); // in the set being played
    uint32_t set();                // 0 the first

    void frame(uint8_t *rdram, Runtime *rt);
    void install(bozo::port::Registry &runtime);
}
