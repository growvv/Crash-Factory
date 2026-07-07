# Kazumi #2150 handleScreenshot static notes

Scope: static prep only. No emulator, hdc, device, or HAP install was used.

## Downloads

- `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\kazumi_screenshot\Kazumi_ohos_2.1.3_unsigned.hap`
  - size: `80677528`
  - sha256: `8C05E5D5BD05754A68DB9D1C46917528934A7C495E158DF28FB9EE0EE9CB8F05`
- `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\kazumi_screenshot\Kazumi_ohos_2.1.4_unsigned.hap`
  - size: `80707760`
  - sha256: `2C031C912D6F69B5E2998201B48D0E5208AAD3C9F34D573FC7192747D30896B3`
- Extracted metadata:
  - `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\kazumi_screenshot\metadata\2.1.3\pack.info`
  - `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\kazumi_screenshot\metadata\2.1.3\module.json`
  - `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\kazumi_screenshot\metadata\2.1.3\pkgSdkInfo.json`
  - `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\kazumi_screenshot\metadata\2.1.4\pack.info`
  - `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\kazumi_screenshot\metadata\2.1.4\module.json`
  - `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\kazumi_screenshot\metadata\2.1.4\pkgSdkInfo.json`
- Source cache for static inspection only:
  - `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\kazumi_screenshot\source-cache`

## Evidence

- Release 2.1.3: https://github.com/ErBWs/Kazumi/releases/tag/2.1.3
- Release 2.1.4: https://github.com/ErBWs/Kazumi/releases/tag/2.1.4
- Fixed commit: https://github.com/ErBWs/Kazumi/commit/b95a059bf78e35fe4569ac1e588d53346e9bba2f
- Compare boundary: https://github.com/ErBWs/Kazumi/compare/2.1.3...2.1.4
- Local static check: `2.1.3..2.1.4` contains `b95a059 fix: handleScreenshot causes a client crash (#2150)`. `b95a059` is ancestor of `2.1.4`, not of `2.1.3`.

## Boundary

- Buggy release HAP: `2.1.3`, tag `edda6a7d13b86f74d73ff23e97b3d4c62cef9783`.
- Fixed release HAP: `2.1.4`, tag `b6b10d58f1bb23983470edba9dbb82659da51afb`.
- Narrow fix commit: `b95a059bf78e35fe4569ac1e588d53346e9bba2f`.
- Code delta for the target bug:
  - `2.1.3 lib/pages/player/player_item.dart`: `handleScreenshot()` calls `playerController.screenshotPng()` before checking `isDesktop()`.
  - `2.1.4 lib/pages/player/player_item.dart`: `isDesktop()` check moved before `playerController.screenshotPng()`, showing toast `桌面端暂未支持保存截图` and returning.
- Release boundary caveat: `2.1.4` includes other commits after `b95a059`, including `aae75b9 fix(player): use safe raw screenshots for isolate encoding`, so release HAPs are not a pure one-commit pair. That later commit changes `PlayerScreenshotService.capturePng()` from `player.screenshot(format: null)` to `player.safeScreenshot(format: null)`.

## Package / Ability / API

Both 2.1.3 and 2.1.4 HAP metadata:

- `bundleName`: `com.predidit.kazumi`
- HAP package name: `entry-default`
- module name/packageName: `entry`
- module type: `entry`
- main ability / mainElement: `EntryAbility`
- ability srcEntry: `./ets/entryability/EntryAbility.ets`
- ability exported: `true`
- deviceTypes: `phone`, `tablet`, `2in1`
- permissions in HAP: `ohos.permission.INTERNET`, `ohos.permission.KEEP_BACKGROUND_RUNNING`, `ohos.permission.GET_NETWORK_INFO`
- pack.info API: compatible `20`, target `23`, releaseType `Release`
- module.json API: minAPIVersion `60000020`, targetAPIVersion `60100023`, compileSdkVersion `6.1.0.105`, compileSdkType `HarmonyOS`
- app versions:
  - 2.1.3: versionCode `20103`, versionName `2.1.3`
  - 2.1.4: versionCode `20104`, versionName `2.1.4`

API20 installability judgment:

- Manifest-wise, the HAPs are API20-compatible and allow `phone`, `tablet`, and `2in1`; API20 is not a manifest blocker.
- Both release assets are unsigned. Actual install may require signing/resigning depending on validation environment.
- For this specific fix, the target should be an OHOS `2in1` target. In source, `isDesktop()` returns true on OHOS only when native `deviceInfo.deviceType == '2in1'`. A normal phone API20 emulator would install/run the app but would not exercise the `b95a059` early-return branch.

## Trigger Path

This is not a startup crash.

Business trigger path:

1. Launch Kazumi.
2. Enter or prepare a playable video route.
3. Open the player page.
4. Show the player controls if hidden.
5. Trigger screenshot by either:
   - tapping the camera icon in the full player panel (`tooltip: '截图'`), or
   - pressing default shortcut `S`.

Source evidence:

- `lib/pages/player/player_item_panel.dart`: screenshot button calls `widget.handleScreenShot()`.
- `lib/utils/constants.dart`: default shortcut maps `screenshot` to `S`.
- `lib/pages/player/player_item.dart`: keyboard action maps `screenshot` to `handleScreenshot()`.
- `lib/pages/player/controller/player_playback_controller.dart`: `screenshotPng()` returns null if `mediaPlayer` is null, otherwise captures via `PlayerScreenshotService.capturePng(player)`.

Need video source/mock:

- To reproduce the buggy 2.1.3 crash on the desktop/2in1 branch, a real `mediaPlayer` is likely needed. If `mediaPlayer` is null, `screenshotPng()` returns null and the code only shows `截图失败：未获取到图像`.
- The HAP includes built-in plugin assets, but live source scraping/network playback is nondeterministic.
- Prefer a deterministic video source/mock/local playback setup for validation. This is validation risk, not trigger difficulty.

## Suggested Difficulty

- Trigger difficulty: `medium`.
- Reason: the business path is not startup and requires reaching an active player page plus a screenshot action, but it is a normal in-app workflow once a playable video route exists.
- Not `very_good` yet. Per latest rule, final case quality can become `very_good` only after `script` / `check` / `check_fixed` run 3 stable rounds.

## Validation Risk

- `medium-high`.
- Risks:
  - unsigned HAPs may need signing/resigning before install.
  - API20 phone emulator is not enough for the target branch; need API20 `2in1` or equivalent desktop-device behavior.
  - video playback/source setup can be flaky if it depends on live websites.
  - release 2.1.4 contains an additional screenshot-related fix (`aae75b9`), so mobile screenshot failures/successes can be confounded. For #2150, validate the OHOS desktop/2in1 early-return behavior.

## Next Validation Plan

1. Use the downloaded `2.1.3` and `2.1.4` HAPs as buggy/fixed release artifacts; sign/resign only if the validation harness requires it.
2. Select an API20 `2in1` target, or explicitly document that a phone emulator cannot exercise this fix branch.
3. Provide deterministic video playback, preferably a mock/local source that creates `mediaPlayer`.
4. `script`: install/launch 2.1.3, enter player, wait for active media, trigger screenshot with camera button or `S`, expect client crash or process failure.
5. `check`: repeat the buggy path and assert crash signature/stability.
6. `check_fixed`: run the same path on 2.1.4, expect no crash and early toast `桌面端暂未支持保存截图`.
7. Repeat `script` / `check` / `check_fixed` for 3 stable rounds before promoting the case to `very_good`.
