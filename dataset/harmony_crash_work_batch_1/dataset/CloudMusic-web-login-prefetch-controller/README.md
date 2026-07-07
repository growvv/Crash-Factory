# CloudMusic WebLogin Prefetch Controller Crash

- Repository: https://github.com/Chenlvin/CloudMusic-HarmonyOSNext
- Fix commit: https://github.com/Chenlvin/CloudMusic-HarmonyOSNext/commit/e6ff6a7cb999f178f9087762bd16972c5bcb5b38
- Fixed release: https://github.com/Chenlvin/CloudMusic-HarmonyOSNext/releases/tag/v1.4.0
- Buggy HAP: `buggy.hap` from release `v1.3.8.1`
- Fixed HAP: `fixed.hap` from release `v1.4.0`
- Bundle / ability: `cc.chenlvin.cloudmusic` / `EntryAbility`
- Environment: HarmonyOS 6.0.0.48 API 20 x86_64 emulator

Trigger: run the bundled CloudMusic API mock, install the app, start once so the app creates its Settings preference file, seed `apiUrl` to `http://10.0.2.2:18084`, then open `My -> Login -> Web Login` with `hdc shell uitest`.

Buggy result: release `v1.3.8.1` creates `jscrash-cc.chenlvin.cloudmusic-*` with `Init error. The WebviewController must be associated with a Web component`, error code `17100001`, at `entry/src/main/ets/pages/login/WebLogin.ets:29`.

Fix boundary: commit `e6ff6a7` removes `aboutToAppear()`, whose only action was calling `this.controller.prefetchPage(...)` before the Web component attached the controller. Release `v1.4.0` enters the same WebLogin page without creating a matching faultlogger entry.

Run `python check.py 127.0.0.1:5555` to validate the buggy crash, and `python check_fixed.py 127.0.0.1:5555` to validate the fixed negative path.
