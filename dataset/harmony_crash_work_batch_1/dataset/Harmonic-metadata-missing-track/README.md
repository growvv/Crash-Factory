# Harmonic Metadata Missing Track

- Repository: https://github.com/shanyan-wcx/Harmonic
- Fix commit: https://github.com/shanyan-wcx/Harmonic/commit/006c099d691656e5a16b854afdf6e7f325d1e754
- Buggy HAP: `buggy.hap` from parent commit `3c027635cc4c4c636940ba46979e42acdeb7b7ee`
- Fixed HAP: `fixed.hap` from commit `006c099d691656e5a16b854afdf6e7f325d1e754`
- Bundle / ability: `com.shanyan.harmonic` / `EntryAbility`
- Environment: HarmonyOS 6.0.0.48 API 20 x86_64 emulator

Trigger: start the app against the bundled local Subsonic mock, open the left menu, enter Albums, then tap `Missing Track Album`. The mock returns one song without a `track` field.

Buggy result: parent commit `3c02763` creates `jscrash-com.shanyan.harmonic-*` with `Cannot read property toString of undefined` at `entry/src/main/ets/pages/AlbumDetail.ets:211`.

Fixed validation: commit `006c099` renders `-` for the missing track and runs the same album-detail path repeatedly without creating a new matching faultlogger entry.

Run `python check.py 127.0.0.1:5555` to validate the buggy crash, and `python check_fixed.py 127.0.0.1:5555` to validate the fixed negative path.
