# react-native-harmony-svg #281

- Repository: https://github.com/react-native-oh-library/react-native-harmony-svg
- Issue: https://github.com/react-native-oh-library/react-native-harmony-svg/issues/281
- Fix PR: https://github.com/react-native-oh-library/react-native-harmony-svg/pull/283
- Buggy HAP: `buggy.hap` from commit `4bef74ab2babce930d19c953e035c5996695ed0e`
- Fixed HAP: `fixed.hap` from commit `cf68d603d4331092e080f94645b91a22e43453e3`
- Bundle / ability: `com.rnoh.tester` / `EntryAbility`
- Environment: HarmonyOS 6.0.0.48 API 20 x86_64 emulator

Trigger: start the tester app with the TextPath SVG demo registered as the React Native root component.

Buggy result: the app creates `cppcrash-com.rnoh.tester-*` with `SIGSEGV(SEGV_MAPERR)` in `librnoh_svg.so`, including `rnoh::svg::SvgTSpan::DrawTextPath`.

Fixed validation: the fixed HAP completed 6 identical start/Home trigger cycles with no new matching SVG TextPath faultlogger entry.

Run `python check.py 127.0.0.1:5555` to validate the buggy crash, and `python check_fixed.py 127.0.0.1:5555` to validate the fixed negative path.
