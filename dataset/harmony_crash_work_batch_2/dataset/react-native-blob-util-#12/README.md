# react-native-blob-util #12

This sample captures the HarmonyOS crash fixed by `react-native-oh-library/react-native-blob-util` PR #13.

The trigger starts `EntryAbility`, whose `aboutToAppear` path calls `ReactNativeBlobUtilReq.isBlobResponse` with no `Content-Type` header. The buggy implementation calls `.toLowerCase()` on an undefined header value and crashes with:

```text
TypeError: Cannot read property toLowerCase of undefined
at isBlobResponse entry (entry/src/main/ets/pages/ReactNativeBlobUtilReq.ets:12:25)
```

Run `python check.py 127.0.0.1:5555` to install `buggy.hap`, trigger the app, and assert the matching `jscrash` faultlogger. Run `python check_fixed.py 127.0.0.1:5555` to install `fixed.hap` and verify six identical launches do not produce the same crash.

Validated device: HarmonyOS 6.0.0.48 / API 20 / x86_64 emulator.
