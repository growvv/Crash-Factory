# libpag #2418

- Repository: https://github.com/Tencent/libpag
- Issue: https://github.com/Tencent/libpag/issues/2418
- Buggy HAP: `buggy.hap` from v4.4.1
- Fixed HAP: `fixed.hap` from v4.4.8
- Bundle / ability: `org.libpag.pagviewer` / `EntryAbility`
- Environment: HarmonyOS 6.0.0.48 API 20 x86_64 emulator

Trigger: start the PAGViewer demo, wait for PAGView surface creation/animation update, press Back, relaunch, then Home.

Buggy result: v4.4.1 creates `cppcrash-org.libpag.pagviewer-*` with `napi_call_threadsafe_function` and `libpag.so` frames.

Fixed validation: v4.4.8 completed 25 identical trigger cycles with no new matching faultlogger entry.

Run `python check.py 127.0.0.1:5555` to validate the buggy crash, and `python check_fixed.py 127.0.0.1:5555` to validate the fixed negative path.
