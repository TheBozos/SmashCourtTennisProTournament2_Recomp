<img src="docs/branding/sct2_banner.png" alt="Smash Court Tennis Pro Tournament 2, native PC port by The Bozos" width="100%">

<div align="center">

# SmashCourtTennisProTournament2_Recomp

**A native Windows and Linux port of *Smash Court Tennis Pro Tournament 2* (NTSC-U, `SLUS-20933`), made by statically recompiling the game's PlayStation 2 code to C++.**<br>
Not an emulator: the game's own MIPS R5900 code, rebuilt as a native program on [BozoEngine](https://github.com/TheBozos/BozoEngine), with the Sony libraries, the graphics and the sound native.

![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-1b8cff)
![Compiler](https://img.shields.io/badge/compiler-GCC%20%7C%20Clang-1b8cff)
![Based on](https://img.shields.io/badge/based%20on-BozoEngine-17a35b)
![Status](https://img.shields.io/badge/status-playable-17a35b)

<img src="docs/screenshots/match_play.jpg" width="49%" alt="A baseline rally on a hard court"> <img src="docs/screenshots/replay.jpg" width="49%" alt="A baseline shot during a replay">
<img src="docs/screenshots/player_select.jpg" width="49%" alt="Andy Roddick and Tim Henman on the player selection screen"> <img src="docs/screenshots/match_intro.jpg" width="49%" alt="World Tournament quarterfinal between Roddick and Blake">
<img src="docs/screenshots/pro_tour_appearance.jpg" width="49%" alt="Choosing a new Pro Tour player's appearance"> <img src="docs/screenshots/pro_tour_mission.jpg" width="49%" alt="A Pro Tour mission to hit NICE serves on clay">

<sub>Captured in the BozoEngine window build. The bottom row shows Pro Tour.</sub>

</div>

> [!IMPORTANT]
> No game files are included: no ELF, IRX modules, data archives, or code generated from them.
> You need **your own copy** of the North American release, PS2 ID **`SLUS-20933`**. The port is built against that disc's executable:
>
> | File | SHA-1 |
> |---|---|
> | `SLUS_209.33` | `34da8370f6aca2c4c51e249cc97162aa03999fe5` |

## Status

[Windows and Linux downloads](https://github.com/TheBozos/SmashCourtTennisProTournament2_Recomp/releases/latest)
include the launcher. [Prepare the game](#for-players) with your own US disc image.

The BozoEngine build runs Exhibition, Arcade, Tutorial, Challenge, Spectator and Pro Tour. In Pro Tour you can
create a player, save to a memory card and finish a tournament match. The [0.2.0 release](CHANGELOG.md)
fixed a bug that stopped the game after a win.

| Milestone | |
|---|:---:|
| Main ELF and its three code overlays recompiled by `bozo-recomp` | ✅ |
| Boot, memory card, disc reads by sector | ✅ |
| Movies: streamed from the disc and held in RAM, with sound | ✅ |
| 2D: menus, text, HUD | ✅ |
| VU0 microcode lifted to C++, collision query native | ✅ |
| VU1 microcode lifted to C++, the frame's VIF1 packets played natively: the 3D | ✅ |
| Music and sound effects (the game's IOP modules on BozoEngine's sound) | ✅ |
| Exhibition, Arcade, Tutorial, Challenge and Spectator | ✅ |
| Pro Tour player creation, saves and tournament matches | ✅ |
| Menus and matches at 60 frames a second in the window build (`sct2`) | ✅ |

✅ works

[RECOMP_NOTES.md](RECOMP_NOTES.md) describes how the port works. [CHANGELOG.md](CHANGELOG.md) lists the releases.

## For players

You build the game yourself, on your PC, from **your own disc**: nothing of the game is in the download. The
[releases](https://github.com/TheBozos/SmashCourtTennisProTournament2_Recomp/releases/latest) have a Windows zip and a
Linux archive.

**Windows.** `SmashCourtTennisProTournament2_Recomp-<version>.zip` holds `SCTPT2 Launcher.exe`, our code with
BozoEngine's, and the build kit (compiler, CMake, Ninja, a static FFmpeg, Python). Unzip it outside `Program Files` with
about 8 GB free, start the launcher, pick your USA disc image (`.iso`, or `.bin` with its `.cue`), click **Prepare the
game**, then **Play**. Requires Windows 10 1903 or newer, a 64-bit CPU and OpenGL 3.3.

**Linux.** `SmashCourtTennisProTournament2_Recomp-<version>-linux.tar.gz` holds `sct2-launcher`, the same code and the
SDL3 and Dear ImGui sources; the compiler, Python and FFmpeg are your system's. The build needs GCC, CMake 3.21+, Ninja,
pkg-config, Python 3 and the development files of FFmpeg (`libavcodec`, `libavutil`), X11 (with its extensions) or
Wayland, OpenGL and PipeWire, PulseAudio or ALSA; **Prepare the game** names the packages to install for Debian,
Ubuntu, Fedora, Arch and openSUSE when one is missing. Extract it anywhere with about 8 GB free and run
`SmashCourtTennisProTournament2_Recomp/sct2-launcher`; the disc picker uses your desktop's file dialog
(xdg-desktop-portal) or zenity. From a clone instead:

```bash
git clone https://github.com/TheBozos/SmashCourtTennisProTournament2_Recomp.git
cd SmashCourtTennisProTournament2_Recomp
python3 scripts/sct2_build.py --disc "/path/to/Smash Court Tennis - Pro Tournament 2 (USA).iso" --out ~/sct2-build
~/sct2-build/SCTPT2/play_sct2.sh
```

`sct2_build.py` checks the disc (the boot ELF's SHA-1, `34da8370...`), extracts `SLUS_209.33`, builds BozoEngine's
recompiler, unpacks the overlays and the IOP modules, generates the code, compiles `sct2` and stages a game folder:
`sct2`, `SLUS_209.33`, `sct2_symbols.txt`, `disc.iso` (a hard link to your image when it can) and `play_sct2.sh`
(`Play SCTPT2.cmd` on Windows). Each step is skipped when its inputs did not change; `--check` only checks a disc. On
16 threads a build from nothing takes about 3 minutes.

**RecompLauncher.** Releases carry a [`recomplauncher.json`](recomplauncher.json), so
[RecompLauncher](https://recomplauncher.com) can install SmashCourtTennisProTournament2_Recomp, check your disc, prepare
the game with the same build, show the video settings and back up the memory cards.

**Saves, settings and logs** live in `%APPDATA%\SmashCourtTennisProTournament2_Recomp` on Windows and
`~/.local/share/sctpt2_recomp` on Linux (`PS2X_USER_DIR` moves them): the memory cards `mc0` and `mc1`, `input.ini`,
`video.ini` and the logs.

**Cheats** (all off by default, never saved), to get through matches quickly while testing: the Cheats tab of the
settings window (F2) switches them while playing, and the variables below turn them on at launch (`sct2-headless` too).

| Variable | Cheat |
|---|---|
| `SCT2_POINTS_TO=1\|2` | Every point goes to that side (1P or 2P), whoever won the rally; the games, sets and the match follow from the game's own scoring |
| `SCT2_SHORT_MATCH=1` | A match not yet started is played as one set of one game (Arcade, Exhibition, Pro Tour...) |
| `SCT2_CHEATS_LOG=1` | Each point's award and each shortened match in the log (`[sct2:cheats]`) |

With both, a Pro Tour tournament is won in a single game.

## How it works

```
SLUS_209.33 ──► bozo-recomp ──► C++ (main ELF)
disc image  ──► tools/sct2_overlays.py ──► 3 code overlays ──► bozo-recomp ──► C++ (one module each)
SLUS_209.33 ──► tools/sct2_vu0_lift.py ──► VU0 and VU1 microcode as C++
                                │
     bozo/port/ (SCTPT2's native graphics, movies, VU programs) + BozoEngine ──► sct2, sct2-headless
```

- The ELF has no symbols. `recomp/sct2_symbols.txt` names the Sony library functions, which BozoEngine runs natively.
- The game unpacks three code overlays from the disc into `.staytrash` (`0x46EA80`). `tools/sct2_overlays.py` unpacks
  them at build time and each is compiled as its own module, chosen at run time by its first bytes.
- `bozo/port/` replaces the game's hardware work: its 2D library, the frame's DMA chain (VIF1 and the lifted VU1
  microcode, the GIF packets they make) and its texture uploads become `Renderer` draws; movies are decoded natively.

## Build (developers)

- Linux (developed on Arch); Windows builds go through the release's build kit (MSYS2 UCRT64 GCC)
- CMake 3.21+, Ninja, GCC or Clang with C++20, Python 3
- FFmpeg development libraries (`libavcodec`, `libavutil`), for the movies
- OpenGL 3.3 and the X11 / Wayland development headers for the window build (SDL3 is fetched and built)
- Your own copy of `SLUS-20933` as a disc image. The manual steps below use `bsdtar` from libarchive to extract `SLUS_209.33`.

### Build and run

```bash
git clone https://github.com/TheBozos/SmashCourtTennisProTournament2_Recomp.git
cd SmashCourtTennisProTournament2_Recomp
scripts/extract_iso.sh "/path/to/Smash Court Tennis - Pro Tournament 2 (USA).iso"   # SLUS_209.33 + disc.iso link -> game/
cmake -S . -B build/bozo -G Ninja -DSCT2_ELF="$PWD/game/SLUS_209.33" -DSCT2_DISC="$PWD/game/disc.iso"
ninja -C build/bozo sct2 sct2-headless
build/bozo/sct2 --iso game/disc.iso
```

`sct2` runs the game in a window in real time (its options are listed at the top of `bozo/sct2_window.cpp`; pads come
from `input.ini`).
`sct2-headless` runs it with no window as fast as it goes: `--frames n`, `--pad-script file` (frame-keyed pad input),
`--card-dir dir`, `--shot-dir dir --shot-frames n,n,...` (CPU-rasterized PNGs of the frames) and `--wav file`.
`-DSCT2_WINDOW=OFF` builds only the headless program. `scripts/remote_bozo_build.sh` builds on another x86-64 Linux
box over ssh.

## Disc facts

| | |
|---|---|
| Boot ELF | `SLUS_209.33`, entry `0x100000`, stripped; `.text` at `0x100000` and a second code segment `.staytrash` at `0x46EA80` |
| Video mode | NTSC (`SYSTEM.CNF` `VER = 1.00`) |
| IOP image | `IOPRP300.IMG` |
| File system | Only `SYSTEM.CNF`, `SLUS_209.33` and `IOPRP300.IMG`; the other ~4.4 GB of the DVD (data, movies) are raw sectors the game reads by LSN |

## Repository layout

| Path | Contents |
|---|---|
| `BozoEngine/` | The engine, fetched at configure time: the TheBozos/BozoEngine release `cmake/bozo_engine.json` pins (version and SHA-256); `-DBOZO_ENGINE_DIR=` points at another checkout |
| `CMakeLists.txt`, `cmake/bozo.cmake` | The build: recompilation, overlays, microcode lifting, the programs |
| `bozo/` | The programs (`sct2_window.cpp`, `sct2_headless.cpp`) and `port/`, SCTPT2's native code |
| `recomp/sct2_symbols.txt`, `recomp/sct2_entries.txt` | The Sony library functions by address; the entry points `bozo-recomp` does not find on its own (jump-table cases) |
| `tools/` | Build-time tools: overlay and IOP module unpacking, microcode lifting, the override list |
| `scripts/` | `sct2_build.py` (the player's build), the release and build-kit makers, disc extraction, remote build, disassembly and IRX helpers |
| `launcher/` | `SCTPT2 Launcher` / `sct2-launcher`: checks the disc, runs `sct2_build.py`, starts the game |
| `tests/` | The build driver's and the release tools' tests (`python3 -m unittest discover -s tests`) |
| `docs/screenshots/` | [More screenshots of the window build](docs/screenshots/) |
| `game/`, `build/` | Created locally, ignored by git: disc files, builds |

Everything derived from the game (disc files, generated code, builds, logs) stays outside this repository.
Never commit or redistribute it.

## Credits

- [BozoEngine](https://github.com/TheBozos/BozoEngine) by The Bozos, the engine and recompiler this port runs on.
- [PS2Recomp](https://github.com/ran-j/PS2Recomp) by ran-j and contributors, which the port was first brought up on.
- *Smash Court Tennis Pro Tournament 2* © Namco (now Bandai Namco Entertainment). This is an unofficial fan project, not affiliated with or endorsed by them.
