# LocalSendLite scan crash candidate notes

Static prep only. No emulator, no hdc/harmony device, no HAP install.

## Downloads

Run dir: `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\localsendlite_scan\run_20260609_055428`

- Buggy HAP: `releases\0.0.9\entry-default-unsigned.hap`
  - size: 5,379,494 bytes
  - sha256: `266594917B4B2A88C70413D5325E355F85800AB344B0DBD02482A3813586403B`
- Fixed HAP: `releases\0.1.0\entry-default-unsigned.hap`
  - size: 5,381,923 bytes
  - sha256: `0514D67CB439C6EDC5A5B7F7C1D267EACAD10FFC1A85B9C8969BAEFB6567C229`
- Source zips:
  - `source\0.0.9.zip`, sha256 `8D3AD9F4B25817B692F483D6EAFBE65CFB4CE11C337002438944F987799DC3F1`
  - `source\0.1.0.zip`, sha256 `809B99499DD3E4A5F56C43611546B43CB530437CAD37146CD72E957A949FE4C2`

## Evidence

- 0.0.9 release: https://github.com/Gokr-ble/LocalSendLite_HarmonyOS_NEXT/releases/tag/0.0.9
  - published: 2025-01-25T16:12:56Z
  - tag commit: `23ea27266f4287bb2fd04ab68925069553d4a7e5`
- 0.1.0 release: https://github.com/Gokr-ble/LocalSendLite_HarmonyOS_NEXT/releases/tag/0.1.0
  - published: 2025-02-10T08:14:16Z
  - body includes: `【修复】特定情况下扫描设备引起闪退的情况`
  - tag commit: `a9c38621e2eaadf124aeb0f3a6f8f16fdbbd38ef`
  - commit message includes the same scan crash fix wording.
- Compare URL: https://github.com/Gokr-ble/LocalSendLite_HarmonyOS_NEXT/compare/23ea27266f4287bb2fd04ab68925069553d4a7e5...a9c38621e2eaadf124aeb0f3a6f8f16fdbbd38ef

## HAP Manifest

Both release HAPs:

- bundle/package: `com.example.localsendlite`
- module/packageName: `entry`
- main ability: `EntryAbility`
- extension ability: `EntryBackupAbility`
- device types: `phone`, `tablet`, `2in1`
- API: compatible 13, target 13, Release
- compiled `minAPIVersion` / `targetAPIVersion`: `50001013`
- version: `versionCode=1000000`, `versionName=1.0.0`
- actions: `action.system.home`, `ohos.want.action.sendData`
- permissions in HAP module.json: `INTERNET`, `GET_NETWORK_INFO`, `GET_WIFI_INFO`, `GET_BUNDLE_INFO`, `STORE_PERSISTENT_DATA`, `PRIVACY_WINDOW`

Compile SDK differs in the HAP metadata: 0.0.9 shows `5.0.1.115`, 0.1.0 shows `5.0.1.112`.

## Boundary

- Buggy boundary: release/tag `0.0.9`, commit `23ea27266f4287bb2fd04ab68925069553d4a7e5`.
- Fixed boundary: release/tag `0.1.0`, commit `a9c38621e2eaadf124aeb0f3a6f8f16fdbbd38ef`.

## Fix Point And Trigger Path

The scan fix is centered on personal hotspot / `0.0.0.0` IP handling.

- 0.0.9 `SendTab.ets`: `scanIPRange` defaults to `NetworkUtil.getIpAddress()` and has no `0.0.0.0` fallback.
- 0.0.9 `ScanLocalNetwork.ets`: `tcpScan()` only skips `remoteIp === localIp`. If local IP is reported as `0.0.0.0`, a manual scan range of `192.168.43.1` can still scan `192.168.43.1`.
- 0.1.0 `SendTab.ets`: maps `scanIPRange === '0.0.0.0'` to `192.168.43.1`.
- 0.1.0 `ScanLocalNetwork.ets`: maps `localIp === '0.0.0.0'` to `192.168.43.1`, skips `192.168.43.1`, and adjusts result IP mapping for `192.168.43.*`.
- 0.1.0 `Index.ets` and `ReceiveTab.ets`: also map displayed/current host IP from `0.0.0.0` to `192.168.43.1`.

Likely crash path from static source:

1. App starts on Receive tab and starts server on port `53317`.
2. In a personal hotspot condition, `NetworkUtil.getIpAddress()` can report `0.0.0.0`.
3. Buggy 0.0.9 Send tab scan is performed against `192.168.43.1`.
4. `scanOneIp()` posts local device info to `http://192.168.43.1:53317/api/localsend/v2/register`.
5. The app's own `handleRegister()` may receive that request and writes `registeredDeviceList` as an array of objects to `AppStorage.deviceList`.
6. `SendTab` renders `localDevices` as `Array<string>` and calls `JSON.parse(item)` for image/name/IP fields. If `item` is already an object, this is a plausible crash point.
7. Fixed 0.1.0 avoids this self-register path by treating `0.0.0.0` as `192.168.43.1` and excluding that IP from scan tasks.

## Trigger Actions

Business actions to validate later:

1. Use buggy 0.0.9 HAP in a personal hotspot / `192.168.43.*` network condition where local IP can be `0.0.0.0`.
2. Launch LocalSendLite. Let Receive tab start the local server.
3. Open Send tab.
4. If scan range is not already `192.168.43.1`, enter `192.168.43.1` in the scan range field.
5. Tap `扫描本地网络`.
6. Observe whether the app crashes while rendering/updating discovered devices.
7. Repeat the same path on fixed 0.1.0 and expect no crash.

## Suggested Difficulty

Recommended: `good`, not `very_good` yet.

Reason: the business path is short, but it depends on a specific personal hotspot / `0.0.0.0` network state. Per current rule, HAP install, SDK, and mock constraints are validation risk rather than trigger difficulty. `very_good` should wait for a final script/check that passes 3 stable rounds.

## Validation Risk

- Both HAPs share the same bundle name and same versionCode/versionName, so they cannot be co-installed and in-app version identity is weak.
- Assets are unsigned debug HAPs.
- Static source/HAP manifest differs in permissions: compiled HAP has extra permissions beyond source `module.json5`.
- Reproduction depends on real network behavior: `NetworkUtil.getIpAddress()` must hit the personal-hotspot `0.0.0.0` case or equivalent.
- A pure emulator/mock path may not reproduce the hotspot gateway/self-register condition.

## Next Validation Plan

Run only when device/HAP operations are allowed by the owner:

1. 0.0.9: clear app data, install, set hotspot condition, run trigger actions, record crash/log. Repeat 3 rounds.
2. 0.1.0: clear app data, install, run the same actions, confirm no crash and no self device entry. Repeat 3 rounds.
3. Mark candidate `very_good` only if all 3 buggy rounds reproduce and all 3 fixed rounds remain stable under the same business path.
