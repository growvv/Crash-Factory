# lottie-react-native #54

This sample captures the HarmonyOS crash fixed by `react-native-oh-library/lottie-react-native` PR #54.

The trigger starts `EntryAbility`, whose `aboutToAppear` path calls `LottieAnimationView.handleColorFilters` with `descriptorWrapper.props.colorFilters` unset. The buggy implementation casts that undefined value to an array and iterates it, producing:

```text
TypeError: Cannot convert a illegal value to a String
at handleColorFilters entry (entry/src/main/ets/pages/LottieAnimationView.ets:35:5)
```

Run `python check.py 127.0.0.1:5555` to install `buggy.hap`, trigger the app, and assert the matching `jscrash` faultlogger. Run `python check_fixed.py 127.0.0.1:5555` to install `fixed.hap` and verify six identical launches do not produce the same crash.

Validated device: HarmonyOS 6.0.0.48 / API 20 / x86_64 emulator.
