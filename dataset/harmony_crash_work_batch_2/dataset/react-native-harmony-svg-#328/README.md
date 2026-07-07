# react-native-harmony-svg #328

This sample captures a native crash in `react-native-oh-library/react-native-harmony-svg` fixed by PR #327.

The buggy tester mounts an SVG `Image` with a remote PNG URL, detaches the image component after 120 ms, and repeats. `script.py` serves the PNG from the host with a 1.2 s delay, so the remote image callback arrives after the component listener has been destroyed. On the buggy build this creates a `cppcrash-com.rnoh.svg` faultlogger entry on `OS_NET_RcpWork`.

Expected buggy signature:

```text
Module name:com.rnoh.svg
Reason:Signal:SIGSEGV(SEGV_MAPERR)
Name:OS_NET_RcpWork
librnoh_svg.so
rnoh::svg::ImageSourceResolver::imageDownloadComplete
rnoh::svg::ResponseCallback
librcp_c.so
```

Run:

```powershell
python check.py 127.0.0.1:5555
python check_fixed.py 127.0.0.1:5555
```

`check.py` installs `buggy.hap` and expects `REPRODUCED`. `check_fixed.py` installs `fixed.hap` and expects `FIXED_NEGATIVE_PASSED`.
