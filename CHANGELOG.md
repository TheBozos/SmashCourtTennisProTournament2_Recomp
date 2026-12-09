# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
the versions [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-12-09

### Added
- Cheats, off by default and never saved: every point to the 1P or 2P side, and short matches (one set of one game). A
  Cheats tab in the settings window (F2) switches them while playing; `SCT2_POINTS_TO`, `SCT2_SHORT_MATCH` and
  `SCT2_CHEATS_LOG` turn them on at launch.

### Changed
- Matches hold 60 frames a second: a match frame takes about half the time it did. VU1 runs a second lifted program
  that keeps flags only where the microcode reads them, and the frame's replay keeps the materials, textures and
  upload layouts it repeats.

### Fixed
- A won Pro Tour match no longer stops the game: the match's end is reached through cases of a jump table
  (0x20A0C0) the recompiler did not find, now given as entry points (`recomp/sct2_entries.txt`).

## [0.1.0] - 2026-12-08

### Added
- The game on BozoEngine: the USA executable (`SLUS_209.33`) and its three code overlays recompiled, every Sony library
  answered natively, the game's IOP modules on BozoEngine's sound. Nothing is emulated: no GS, VIF, DMA controller or
  IOP.
- The VU0 and VU1 microcode lifted to C++ at build time, the frame's VIF1 packets played natively: courts, stadiums,
  players, shadows, the HUD and the replays.
- Movies decoded with FFmpeg from your disc image, with their sound.
- Exhibition, Arcade, Tutorial, Challenge and Spectator play, with music and sound effects; memory cards in the user
  folder (`%APPDATA%\SmashCourtTennisProTournament2_Recomp`, `~/.local/share/sctpt2_recomp` on Linux).
- `sct2`, the window build: SDL3 and OpenGL 3.3, held to 60 frames a second, pads from `input.ini`.
- Windows: `SCTPT2 Launcher.exe` and the build kit. The launcher checks your disc image, builds the game from it on your
  PC with the kit (no MSYS2, Python or network needed) and starts it.
- Linux: `sct2-launcher`, the same launcher, building with the system's compiler.
- `scripts/sct2_build.py`: the whole build from a disc image (check, extract, configure, recompile, compile, stage),
  each step skipped when its inputs did not change.
- `recomplauncher.json`, so RecompLauncher can install the game, check the disc, build it and back up the memory cards.

### Changed
- BozoEngine is a pinned release (`cmake/bozo_engine.json`, 0.7.47) fetched at configure time instead of a submodule.

### Known limits
- Matches run at 35 to 60 frames a second on a desktop CPU: the lifted VU1 microcode is most of a match frame.
- Pro Tour is checked up to its profile screen.
