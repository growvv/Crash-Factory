# HPRichText #79

- Repository: https://github.com/asasugar/HPRichText
- Issue: https://github.com/asasugar/HPRichText/issues/79
- Buggy HAP: `buggy.hap` from v3.0.6
- Fixed HAP: `fixed.hap` from v3.0.7
- Bundle / ability: `com.asasugar.myapplication` / `EntryAbility`
- Environment: HarmonyOS 6.0.0.48 API 20 x86_64 emulator

Trigger: start the demo page that renders issue HTML with a `font-family` style containing quoted font names.

Buggy result: v3.0.6 creates `jscrash-com.asasugar.myapplication-*` with `Cannot read property artUIStyleObject of undefined` in `html-parser.ts:510`.

Fixed validation: v3.0.7 completed 6 identical start/Home trigger cycles with no new matching faultlogger entry.

Run `python check.py 127.0.0.1:5555` to validate the buggy crash, and `python check_fixed.py 127.0.0.1:5555` to validate the fixed negative path.
