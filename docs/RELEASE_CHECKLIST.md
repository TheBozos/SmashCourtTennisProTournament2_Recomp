# Release checklist

Use a scratch user folder for every automated run. Keep game data and generated code out of Git and release zips.
A successful build is not a publication: this checklist records what was actually verified, and the owner publishes the
draft by hand.

## Source and CI

- [x] BozoEngine is a release of the engine, pinned by version and SHA-256 in `cmake/bozo_engine.json` (0.7.47).
- [x] Release-tool CI passes on Windows and Linux; the release workflow's test build passes.
- [ ] The tagged release build passes.
- [x] The headless Arcade route (8,000 frames, the same pad script) gives the same shots and sound as the previous
  `master`, or the differences are the release's intent: identical through BozoEngine 0.7.47, the window fixes and
  the lifted microcode's flag ring (56.5 s instead of 165 s before the texture fix).

## Timing and rendering

- [x] Menus and movies run at 60 frames a second in the window build; movies keep their sound in time.
- [x] A match's frame rate on the development PC is recorded in the release notes' known limits.
- [x] The window build boots to the title, reaches a match and plays it through, with music and sound effects.

## Packages

- [x] `SmashCourtTennisProTournament2_Recomp-<version>.zip` contains one `SmashCourtTennisProTournament2_Recomp/`
  folder with `SCTPT2 Launcher.exe`, the build kit, `source/` and the licences.
- [x] The player zip passes `make_release.py --verify-zip` and its SHA-256 check. It contains no game file.
- [ ] The corresponding-source zip and the licences accompany the release.
- [x] README states Windows 10 1903 or newer, a 64-bit CPU, OpenGL 3.3 and the free space a build needs.
- [x] Extract the player zip, then build from the USA disc with only its bundled kit: under Proton, `SCTPT2
  Launcher.exe --selftest` built the game in 3:18 and played it for 60 s (this found the IOP module path bug).
- [ ] The same build offline, on Windows itself.
- [x] A path with spaces and an accent (`Jérôme Games`), on Windows (Proton) and Linux; a failed build resumed
  where it stopped; Play.
- [ ] Cancellation and restart.
- [x] `SmashCourtTennisProTournament2_Recomp-<version>-linux.tar.gz` contains one folder with `sct2-launcher` (0755),
  passes `make_release.py --verify-zip` and its SHA-256 check, and contains no game file.
- [x] Linux: extract the archive, then build from the USA disc with the system's toolchain and the archive's sources;
  Play starts the game (`sct2-launcher --selftest`: built in 1:33, played 40 s, closed cleanly).

## Clean-PC and player acceptance

- [ ] On a fresh standard-user Windows installation: SmartScreen/Mark of the Web, Defender, no MSYS2/Python/git
  installed.
- [ ] A gamepad and 150%/200% display scaling checked on real hardware.
- [ ] Memory cards save and load; movies, menus and matches feel right to the owner.
- [x] Remaining limitations are recorded in the release notes before publication.

The development PC can verify the build-kit flow under Proton, but cannot prove the fresh-OS, SmartScreen or real
high-DPI checks by itself.
