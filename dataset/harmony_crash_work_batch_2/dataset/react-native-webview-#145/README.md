# react-native-webview #145

This sample captures the HarmonyOS postMessage crash fixed by `react-native-oh-library/react-native-webview` PR #146.

The trigger starts `EntryAbility`, whose `aboutToAppear` path calls a minimal `RNCWebView.postMessage`. The buggy implementation assumes `createWebViewEvent("onMessage")` returned a valid object and writes `result.data`, producing:

```text
TypeError: Obj is not a Valid object
at postMessage entry (entry/src/main/ets/pages/RNCWebView.ets:30:7)
```

Run `python check.py 127.0.0.1:5555` to install `buggy.hap`, trigger the app, and assert the matching `jscrash` faultlogger. Run `python check_fixed.py 127.0.0.1:5555` to install `fixed.hap` and verify six identical launches do not produce the same crash.

Validated device: HarmonyOS 6.0.0.48 / API 20 / x86_64 emulator.
