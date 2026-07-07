# Easy-Slimming TargetWeightSettingDialog @Prop Function Crash

This sample captures an Easy-Slimming runtime crash fixed by PR #40.

Buggy commit `34c9a64` constructs `TargetWeightSettingDialog` from `Index.ets` and passes function callbacks through `@Prop` fields:

- `onTargetChange: (target: TargetWeightRecord) => void`
- `onDismiss: () => void`

On the API 20 HarmonyOS emulator, ArkUI state management rejects a function value assigned to `@Prop`. The app crashes during initial render before the hidden target-weight dialog can be opened.

The fix commit `460ded3` changes the dialog to use `@Link currentTarget` and `@Link dialogVisible` instead of callback props. The fixed HAP in this sample is built from `4676d4b`, the first local compiling boundary after the PR #40 merge.

## Trigger

```powershell
python script.py 127.0.0.1:5555 1
```

The script launches `com.example.myapplication/EntryAbility`, probes the UI through `hdc shell uitest dumpLayout`, and clicks `设置目标体重` if the fixed build reaches the home page. In the buggy build, the crash is raised while the home page constructs `TargetWeightSettingDialog`.

## Validation

```powershell
python check.py 127.0.0.1:5555
python check_fixed.py 127.0.0.1:5555 3
```

`check.py` passes when a new `jscrash-com.example.myapplication-*` faultlogger contains the target `@Prop 'onTargetChange'` function validation signature.

`check_fixed.py` installs `fixed.hap`, runs three launch-plus-button-click cycles, requires the home page to render each time, and fails if any new package jscrash appears.

