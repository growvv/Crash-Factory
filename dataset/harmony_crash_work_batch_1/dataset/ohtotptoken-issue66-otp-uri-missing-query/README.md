# ohtotptoken #66 OTP URI Missing Query

This sample covers SolidFaker/ohtotptoken issue #66. The app crashes while parsing an unexpected OTP URI shape for a TOTP token. The fix commit `cb1ed6e` guards both the OTP label split and the query split before calling `toLowerCase()`.

## Trigger

Install `buggy.hap` and run `script.py`. The seeded build launches `EntryAbility` and opens `TOTPConfigDialog` once with:

```text
otpauth://totp/Tencent%20Cloud%20Services
```

The URI has no `?secret=...` query component. In the buggy build, `addNewConfigOTP()` calls `otp_url.href.split('?')[1].toLowerCase()` and throws a `TypeError`.

## Expected Result

- `python check.py 127.0.0.1:5555` installs `buggy.hap` and reproduces a jscrash with `OTPConfigDialog.ets:69:46`.
- `python check_fixed.py 127.0.0.1:5555` installs `fixed.hap` and repeats the same trigger for three cycles without a new matching jscrash.

## Notes

The HAPs are unsigned local debug builds emitted by hvigor before `SignHap`. They were install-tested on `CodexBatch2API20` via `hdc install -r`. The deterministic seed hook is present in both builds and does not change the parser code that contains the bug or the upstream fix.
