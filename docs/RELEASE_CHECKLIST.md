# Release checklist

Use a scratch user folder for every automated run. Keep game data and generated code out of Git and release zips.
A successful build is not a publication: this checklist records what was actually verified, and the owner publishes the
draft by hand.

## Source and CI

- [ ] BozoEngine is a release of the engine, pinned by version and SHA-256 in `cmake/bozo_engine.json`.
- [ ] Release-tool CI passes on Windows and Linux; the tagged release build passes.
- [ ] The headless Arcade route (8,000 frames, the same pad script) gives the same shots and sound as the previous
  `master`, or the differences are the release's intent.

## Timing and rendering

- [ ] Menus and movies run at 60 frames a second in the window build; movies keep their sound in time.
- [ ] A match's frame rate on the development PC is recorded in the release notes' known limits.
- [ ] The window build boots to the title, reaches a match and plays it through, with music and sound effects.

## Packages

- [ ] `SmashCourtTennisProTournament2_Recomp-<version>.zip` contains one `SmashCourtTennisProTournament2_Recomp/`
  folder with `SCTPT2 Launcher.exe`, the build kit, `source/` and the licences.
- [ ] The player zip passes `make_release.py --verify-zip` and its SHA-256 check. It contains no game file.
- [ ] The corresponding-source zip and the licences accompany the release.
- [ ] README states Windows 10 1903 or newer, a 64-bit CPU, OpenGL 3.3 and the free space a build needs.
- [ ] Extract the player zip, then build from the USA disc with only its bundled kit, offline.
- [ ] Test a path with spaces/non-ASCII, cancellation/resume, Play and restart.
- [ ] `SmashCourtTennisProTournament2_Recomp-<version>-linux.tar.gz` contains one folder with `sct2-launcher` (0755),
  passes `make_release.py --verify-zip` and its SHA-256 check, and contains no game file.
- [ ] Linux: extract the archive, then build from the USA disc with the system's toolchain and the archive's sources;
  Play starts the game.

## Clean-PC and player acceptance

- [ ] On a fresh standard-user Windows installation: SmartScreen/Mark of the Web, Defender, no MSYS2/Python/git
  installed.
- [ ] A gamepad and 150%/200% display scaling checked on real hardware.
- [ ] Memory cards save and load; movies, menus and matches feel right to the owner.
- [ ] Remaining limitations are recorded in the release notes before publication.

The development PC can verify the build-kit flow under Proton, but cannot prove the fresh-OS, SmartScreen or real
high-DPI checks by itself.
