# extended_text #4

- Repository: https://github.com/HarmonyCandies/extended_text
- Issue: https://github.com/HarmonyCandies/extended_text/issues/4
- Fix PR: https://github.com/HarmonyCandies/extended_text/pull/6
- Buggy HAP: `buggy.hap` from commit `ea3a2d0ff28b26c5cf3b0bb90efa7b79a8321bda`
- Fixed HAP: `fixed.hap` from commit `33e6656cfe6976333ac7c1a5e03e7f03e3e4fee5`
- Bundle / ability: `com.example.extended_text` / `EntryAbility`
- Environment: HarmonyOS 6.0.0.48 API 20 x86_64 emulator

Trigger: start the demo page that renders `ExtendedText` with `joinZeroWidthSpace:true`, `TextOverflowPosition.auto`, and a `keepVisible` highlighted span.

Buggy result: the app creates `jscrash-com.example.extended_text-*` with `Cannot read property getRectsForPlaceholders of undefined` in `extended_text/src/main/ets/components/Paragraph.ets:62`.

Fixed validation: the fixed HAP completed 6 identical start/Home trigger cycles with no new matching faultlogger entry.

Run `python check.py 127.0.0.1:5555` to validate the buggy crash, and `python check_fixed.py 127.0.0.1:5555` to validate the fixed negative path.
