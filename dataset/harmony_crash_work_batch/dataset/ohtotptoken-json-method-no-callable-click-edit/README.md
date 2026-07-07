# ohtotptoken JSON Method No Callable Click Edit

- Repository: https://github.com/SolidFaker/ohtotptoken
- Fix commit: https://github.com/SolidFaker/ohtotptoken/commit/7181501f0ba3fdbf36f9e54ea56f057c2dea3b0e
- Buggy HAP: `buggy.hap`, local seeded build from `e82747e5782501f4e9f30f3b7b917c80ebfe4aad`
- Fixed HAP: `fixed.hap`, local seeded build from `7181501`
- Bundle / ability: `lri.enbin.totptoken` / `EntryAbility`
- Environment: HarmonyOS 6.0.0.48 API 20 x86_64 emulator
- Quality: `very_good`; buggy 3/3 and fixed 3/3 strict validation passed on 2026-06-09.

Trigger: start the app, tap the Token tab, swipe the seeded `CodexIssuer` TOTP row from right to left, then tap the right-side edit action. The app opens the normal TOTP edit dialog with a token config that came from JSON storage.

Buggy result: commit `e82747e` creates `jscrash-lri.enbin.totptoken-*` with `TypeError: undefined is not callable` at `entry/src/main/ets/utils/TOTPConfigDialog.ets:120:25`. The dialog parsed `conf_json` into a plain object and then called `this.conf.setTokenIssuer(value)`.

Fixed validation: commit `7181501` runs the same click-edit path and leaves the edit dialog visible. The fix avoids calling the missing instance method on JSON-deserialized objects.

Trigger difficulty: `medium`. This is not a startup crash. It requires seeded business data plus a multi-step UI path: enter the Token tab, reveal row actions with a swipe, and click edit.

Run `python check.py 127.0.0.1:5555 3` to validate the buggy crash over three trigger cycles, and `python check_fixed.py 127.0.0.1:5555 3` to validate the fixed negative path over three cycles.
