# LinysBrowser_NEXT issue #61 static notes

Scope: static only. No emulator, no hdc/harmony device, no HAP install.

## Evidence

- Issue: https://github.com/awaLiny2333/LinysBrowser_NEXT/issues/61
  - Opened 2025-07-31. Closed/completed.
  - Crash log: `Version:1.7.8`, `VersionCode:1000026`, `Error message:File exists`.
  - Stack: `copy_from_uri_to_sandbox` -> `drop_to_scratching_board` -> `meowTitleBar`.
  - Owner comment: scratching board copies dropped content into sandbox; likely dragged item collides with an existing same-name file.
- Fix commit: https://github.com/awaLiny2333/LinysBrowser_NEXT/commit/5bf51ffdfce57078658703dbb339319add006320
  - Parent: `c1d9a9ccac7a6d92b8b22d507db6af54e42a70c9`.
  - Subject says dropped Scratching Board images are renamed with timestamp to prevent collision.
  - Old `copy_from_uri_to_sandbox`: target path was `filesDir + '/' + to + '/' + decodeURI(file_name)` then `fs.copyFileSync(from_path, target_dir)`.
  - Fixed `copy_from_uri_to_sandbox`: decodes/truncates name, prefixes `Date.now().toString() + '-'`, then copies to `target_path`.
- Trigger source path:
  - `meowTitleBar.ets` uses `.allowDrop(allow_drop_types())` and `.onDrop((e) => drop_to_scratching_board(e))`.
  - `meowTabsHorizontal.ets` and `meowTabsVertical.ets` have the same drop handler.
  - `drop_to_scratching_board` accepts `IMAGE` records and calls `copy_from_uri_to_sandbox(imageUri, 'web-drag-image-cache')`.

## Downloaded Artifacts

- Public release HAPs:
  - `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\linys_issue61\v1.7.8-beta-HMOS-home-default-unsigned.hap`
    - Size: 4,754,660 bytes
    - SHA256: `82D8802153CA18D047E58AC3CD65746AA08D31E4CAD5B6F4F156B204EC15C3B8`
    - Asset URL: https://github.com/awaLiny2333/LinysBrowser_NEXT/releases/download/v1.7.8-beta/HMOS-home-default-unsigned.hap
  - `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\linys_issue61\v1.7.9-beta-HMOS-home-default-unsigned.hap`
    - Size: 5,761,550 bytes
    - SHA256: `E5BA77AFD4B760E744C357B6A137A735259B1432259DE1A604468D3FB9C6E216`
    - Asset URL: https://github.com/awaLiny2333/LinysBrowser_NEXT/releases/download/v1.7.9-beta/HMOS-home-default-unsigned.hap
- Boundary HAPs exported from repo `build_auto`:
  - `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\linys_issue61\c1d9a9c-parent-build_auto-HMOS-home-default-unsigned.hap`
    - Size: 4,811,241 bytes
    - SHA256: `5591763928983177DA8218F42774ED28CA4547B590BB929D7CACE231988B8AF5`
  - `E:\CodeE\vibe51\home\harmony_crash_work_batch3\downloads\linys_issue61\5bf51ff-fixed-build_auto-HMOS-home-default-unsigned.hap`
    - Size: 4,723,525 bytes
    - SHA256: `4144CC932C929F4DFAA7B757912B91D35AD8177E5B8C4C143ADB74583BFCB87D`

## Package / Ability / API

- Public v1.7.8-beta HAP:
  - bundle: `com.next.liny.linysbrowserNEXT`
  - module: `home`, entry, devices `default,tablet,2in1`
  - ability: `HomeAbility`, `./ets/homeability/HomeAbility.ets`, exported
  - version: `1.7.8`, code `1000026`
  - compileSdkVersion `5.1.1.208`, min API raw `50005017`, target API raw `50101019`
  - pack API: compatible `17`, target `19`, release `Release`
- Public v1.7.9-beta HAP:
  - bundle: `com.next.liny.linysbrowserNEXT`
  - module: `home`, entry, devices `default,tablet,2in1`
  - ability: `HomeAbility`, `./ets/homeability/HomeAbility.ets`, exported, launchType `specified`
  - version: `1.7.9`, code `1000027`
  - compileSdkVersion `6.0.0.47`, min API raw `50005017`, target API raw `60000020`
  - pack API: compatible `17`, target `20`, release `Release`
- Boundary build_auto HAPs at parent/fix:
  - both bundle `com.next.liny.linysbrowserNEXT`, ability `HomeAbility`
  - both version `1.7.8`, code `1000026`
  - compileSdkVersion `5.1.1.202`, target API raw `50101019`
  - pack API: compatible `17`, target `19`, release `Release`

## Buggy / Fixed Boundary

- Buggy code boundary: parent `c1d9a9ccac7a6d92b8b22d507db6af54e42a70c9`.
- Fixed code boundary: `5bf51ffdfce57078658703dbb339319add006320`.
- Important release caveat: public tag `v1.7.8-beta` contains `5bf51ff`, so the public release HAP named v1.7.8-beta is not a reliable buggy artifact. The issue log also says version 1.7.8/1000026, matching the parent/fix `build_auto` HAPs, so runtime A/B should prefer `c1d9a9c-parent-build_auto...hap` vs `5bf51ff-fixed-build_auto...hap` if installable.

## Trigger Seed / Actions

- Seed page: any page showing an image whose drag record becomes `uniformDataChannel.Image` with `imageUri` ending in a stable basename, e.g. `same.png`.
- Bug trigger:
  1. Open the seed page in the app.
  2. Drag the image onto the title bar, horizontal tabs, vertical tabs, or visible scratching board drop zone.
  3. Repeat the same image drag without clearing `filesDir/web-drag-image-cache`.
  4. Buggy parent copies to the same sandbox target and should throw `File exists`.
- Alternative lower-level seed if UI drag is not automatable: use an `IMAGE` drop record whose `imageUri` is `file://.../same.png`, or pre-create `filesDir/web-drag-image-cache/same.png` then trigger one image drop. Directly calling `copy_from_uri_to_sandbox` twice proves the storage collision but is only a surrogate, not full business-path validation.

## Suggested Difficulty / Risk

- Suggested candidate level: `good`, not `very_good` yet.
- Business trigger difficulty: easy to medium. It is a simple repeated same-image drag into an existing app drop target.
- Validation risk: medium/high until runtime automation is proven. Main risks are acquiring a real `IMAGE` drag record from WebView and using the correct buggy HAP, because public v1.7.8-beta already contains the fix. SDK/API differences and unsigned/debug HAP handling are verification risks, not business trigger difficulty.
- Per latest rule: final `script/check/check_fixed` must pass 3 stable rounds before upgrading to `very_good`.

## Next Runtime Plan

1. Use `c1d9a9c-parent-build_auto-HMOS-home-default-unsigned.hap` as buggy and `5bf51ff-fixed-build_auto-HMOS-home-default-unsigned.hap` or public v1.7.8/v1.7.9 as fixed.
2. Prepare a local/static HTML seed with an image named `same.png`; ensure repeated drag produces the same `imageUri` basename.
3. For each round, clear app data, open seed page, drag image twice to TitleBar/Tabs/Scratching Board.
4. Buggy check expectation: second drag raises `File exists` / JS crash.
5. Fixed check expectation: second drag does not crash; saved sandbox URI/name is timestamp-prefixed.
6. Repeat 3 rounds for both `check` and `check_fixed`.
