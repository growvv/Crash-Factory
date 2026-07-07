# Aigis #9

- Repository: https://github.com/iamhyc/Aigis
- Issue: https://github.com/iamhyc/Aigis/issues/9
- Buggy HAP: `buggy.hap` from tag `v0.2.1` / commit `edd3b1e3be9a591cd6648411133705a4db4af23b`
- Fixed HAP: `fixed.hap` from tag `v0.2.2` / commit `51115475376450ff9e0303f358f1dc8b4543678b`
- Bundle / ability: `com.atomicservice.5765880207855519999` / `EntryAbility`
- Environment: HarmonyOS 6.0.0.48 API 20 x86_64 emulator

Trigger: start the seeded Aigis app, left-swipe the first OTP item, then click the edit button revealed by the swipe action.

Buggy result: v0.2.1 creates `jscrash-com.atomicservice.5765880207855519999-*` with `Cannot read property issuer of undefined` at `entry/src/main/ets/pages/ItemEditPage.ets:22`.

Fixed validation: v0.2.2 runs the same swipe/edit trigger path repeatedly without creating a new matching faultlogger entry.

Run `python check.py 127.0.0.1:5555` to validate the buggy crash, and `python check_fixed.py 127.0.0.1:5555` to validate the fixed negative path.
