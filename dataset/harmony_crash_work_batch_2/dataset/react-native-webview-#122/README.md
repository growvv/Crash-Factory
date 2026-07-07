# react-native-webview #122

This sample captures the HarmonyOS empty-uri WebView crash fixed by `react-native-oh-library/react-native-webview` PR #123.

The trigger starts `EntryAbility`, waits for a real Harmony `Web` component to attach its controller, then calls the buggy `registerPostMessage` path with `source.uri` unset. The buggy implementation calls `WebviewController.loadUrl(undefined, headers)`, producing:

```text
BusinessError 401: Parameter error. The type of 'url' is invalid.
at registerPostMessage entry (entry/src/main/ets/pages/RNCWebViewUriProbe.ets:13:5)
```

Run `python check.py 127.0.0.1:5555` to install `buggy.hap`, trigger the app, and assert the matching `jscrash` faultlogger. Run `python check_fixed.py 127.0.0.1:5555` to install `fixed.hap` and verify six identical launches do not produce the same crash.

Validated device: HarmonyOS 6.0.0.48 / API 20 / x86_64 emulator.
