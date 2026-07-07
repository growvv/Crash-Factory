# HPRichText #44

- Repository: https://github.com/asasugar/HPRichText
- Issue: https://github.com/asasugar/HPRichText/issues/44
- Buggy HAP: `buggy.hap` from v2.2.0
- Fixed HAP: `fixed.hap` from v2.2.1
- Bundle / ability: `com.asasugar.myapplication` / `EntryAbility`
- Environment: HarmonyOS 6.0.0.48 API 20 x86_64 emulator

Trigger: start the demo page that renders the issue HTML with adjacent `<font>` inline tags.

Buggy result: v2.2.0 creates `jscrash-com.asasugar.myapplication-*` with `Cannot read property push of undefined` in `html-parser.ts:405`.

Fixed validation: v2.2.1 completed 6 identical start/Home trigger cycles with no new matching faultlogger entry.

Run `python check.py 127.0.0.1:5555` to validate the buggy crash, and `python check_fixed.py 127.0.0.1:5555` to validate the fixed negative path.
