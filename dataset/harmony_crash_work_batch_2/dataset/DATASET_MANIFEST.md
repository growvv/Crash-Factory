# Harmony Crash Dataset Manifest

Dataset: `themis-extension-harmony-crash-2026-06`

Validated device: HarmonyOS 6.0.0.48(SP1DEVC00E47R4P11) / API 20 / x86_64 emulator / `127.0.0.1:5555`.

Each accepted sample includes `buggy.hap`, `fixed.hap`, `harmonyos_sdk.txt`, `crash_stack.txt`, `script.py`, `check.py`, `check_fixed.py`, `metadata.json`, and `README.md`.

| # | Sample | Repo / Issue | Package | Validation |
|---:|---|---|---|---|
| 1 | `extended_text-#4` | [#4](https://github.com/HarmonyCandies/extended_text/issues/4) | `com.example.extended_text` | Buggy commit ea3a2d0 creates a jscrash on first launch with TypeError Cannot read property getRectsForPlaceholders of undefined in extended_text/src/main/ets/components/Paragraph.ets:62. Fixed commit 33e6656 completed 6 identical start/Home trigger cycles without a new matching jscrash. |
| 2 | `HPRichText-#44` | [#44](https://github.com/asasugar/HPRichText/issues/44) | `com.asasugar.myapplication` | Buggy v2.2.0 creates a jscrash for com.asasugar.myapplication on first launch. Fixed v2.2.1 completed 6 identical start/Home trigger cycles without a new matching faultlogger entry. |
| 3 | `HPRichText-#79` | [#79](https://github.com/asasugar/HPRichText/issues/79) | `com.asasugar.myapplication` | Buggy v3.0.6 creates a jscrash for com.asasugar.myapplication on first launch. Fixed v3.0.7 completed 6 identical start/Home trigger cycles without a new matching faultlogger entry. |
| 4 | `libpag-#2418` | [#2418](https://github.com/Tencent/libpag/issues/2418) | `org.libpag.pagviewer` | Buggy v4.4.1 x86_64 HAP creates a cppcrash for org.libpag.pagviewer on the first trigger cycle. Fixed v4.4.8 x86_64 HAP completed 25 identical trigger cycles with no new matching faultlogger entry. |
| 5 | `lottie-react-native-#54` | [#54](https://github.com/react-native-oh-library/lottie-react-native/pull/54) | `com.example.lottie54buggy / com.example.lottie54fixed` | The buggy HAP creates a jscrash with TypeError: Cannot convert a illegal value to a String at LottieAnimationView.ets:35. The fixed HAP completed six identical launches without a new matching jscrash. |
| 6 | `react-native-blob-util-#12` | [#12](https://github.com/react-native-oh-library/react-native-blob-util/issues/12) | `com.example.blob12buggy / com.example.blob12fixed` | The buggy HAP creates a jscrash with TypeError: Cannot read property toLowerCase of undefined at ReactNativeBlobUtilReq.ets:12. The fixed HAP completed six identical launches without a new matching jscrash. |
| 7 | `react-native-harmony-svg-#281` | [#281](https://github.com/react-native-oh-library/react-native-harmony-svg/issues/281) | `com.rnoh.tester` | Buggy commit 4bef74a creates a cppcrash on first launch with SIGSEGV in librnoh_svg.so SvgTSpan::DrawTextPath. Fixed commit cf68d60 completed 6 identical start/Home trigger cycles without a new matching cppcrash. |
| 8 | `react-native-harmony-svg-#328` | [#328](https://github.com/react-native-oh-library/react-native-harmony-svg/issues/328) | `com.rnoh.svg` | Buggy commit f26d76e creates a cppcrash on the OS_NET_RcpWork thread with SIGSEGV in librnoh_svg.so ImageSourceResolver::imageDownloadComplete and ResponseCallback. Fixed commit 1a12e66 completed the same delayed-image trigger window without a new matching cppcrash. |
| 9 | `react-native-webview-#122` | [#122](https://github.com/react-native-oh-library/react-native-webview/issues/122) | `com.example.webview122buggy / com.example.webview122fixed` | The buggy HAP creates a jscrash with BusinessError 401: Parameter error. The type of 'url' is invalid at RNCWebViewUriProbe.ets:13. The fixed HAP completed six identical launches without a new matching jscrash. |
| 10 | `react-native-webview-#145` | [#145](https://github.com/react-native-oh-library/react-native-webview/issues/145) | `com.example.webview145buggy / com.example.webview145fixed` | The buggy HAP creates a jscrash with TypeError: Obj is not a Valid object at RNCWebView.ets:30. The fixed HAP completed six identical launches without a new matching jscrash. |

Run checks from a sample directory with `python check.py 127.0.0.1:5555` and `python check_fixed.py 127.0.0.1:5555`.

Skipped candidates and investigation notes are recorded in `E:\CodeE\vibe51\home\harmony_crash_dataset_worklog.md`.
