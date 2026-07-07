# PicACG_Next Clear Empty History Crash

This sample reproduces the PicACG_Next crash fixed by commit `cefd89ed5f44d785ef6e3059e1ae709a0fbdb308`.

On a clean app state, `HistoryUtil.clear()` receives an empty history array. The buggy version checks only `if (hisIds)`, so it calls `distributedKVStore.deleteBatch([])` and the ArkData API throws error `401`. The fixed version checks `if (hisIds?.length)` and skips the empty batch delete.

Run:

```bash
python check.py 127.0.0.1:5555
python check_fixed.py 127.0.0.1:5555 3
```

Expected results:

- `check.py` prints `REPRODUCED` and writes the matching faultlogger to `last_faultlogger.txt`.
- `check_fixed.py` prints `FIXED_NEGATIVE_PASSED`.
