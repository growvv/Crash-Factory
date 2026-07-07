# Dictionareow Default Dictionary Info Crash

- Repository: https://github.com/awaLiny2333/Dictionareow
- Fix commit: https://github.com/awaLiny2333/Dictionareow/commit/0d5b95c69f6f2607fb718be6e2761d346f8d679c
- Buggy HAP: `buggy.hap`, local API20 compatibility build from tag `0.1.1`
- Fixed HAP: `fixed.hap`, local API20 compatibility build from tag `0.1.2`
- Bundle / ability: `meow.liny.dictionary.meow` / `MeowAbility`
- Environment: HarmonyOS 6.0.0.48 API 20 x86_64 emulator
- Quality: `very_good`; buggy 3/3 and fixed 3/3 strict validation passed on 2026-06-09.

Trigger: start the app on a fresh install with no MDX dictionaries, wait for the main screen to render, then tap the bottom-left Info entry. The crash occurs while the Info/settings panel renders the default dictionary selector.

Buggy result: version `0.1.1` creates `jscrash-meow.liny.dictionary.meow-*` with `TypeError: Cannot read property mdx of undefined` at `meow/src/main/ets/pages/Index.ets:179:97`. The buggy code indexes `meowLibrarian.bundles[defaultDictBundleIndex]` and then reads `.mdx` even when the bundle is absent.

Fixed validation: version `0.1.2` uses optional chaining on the bundle before reading `.mdx`, so the same Info click path should not create a matching jscrash.

Trigger difficulty: `simple`. This is not a startup crash, but the business path is short: one normal launch, one wait for initial rendering, and one Info click. Build/SDK compatibility work is recorded separately and is not counted as trigger difficulty.

Run `python check.py 127.0.0.1:5555 3` to validate the buggy crash over three trigger cycles, and `python check_fixed.py 127.0.0.1:5555 3` to validate the fixed negative path over three cycles.
