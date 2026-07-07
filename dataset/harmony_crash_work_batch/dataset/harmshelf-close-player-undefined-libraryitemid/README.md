# Harmshelf Close Player Undefined `libraryItemId`

This sample captures a non-startup HarmonyOS crash in Harmshelf, an Audiobookshelf client.

Buggy v2.2.0 crashes after the user opens an audiobook, starts playback, opens the player menu, and selects the close-player action. Closing clears `playingItem`, but the player UI still re-renders and force-unwraps `this.playingItem!.libraryItemId` in `Play.ets`, producing `Cannot read property libraryItemId of undefined`.

Fixed v2.2.1 changes the player UI to use null-safe access around `playingItem`, so the same close-player path returns to the detail/library UI without a new Harmshelf faultlogger.

Quality: `very_good`; buggy 3/3 and fixed 3/3 strict validation passed on 2026-06-09.

## Artifacts

- `buggy.hap`: v2.2.0 seeded PackageHap artifact.
- `fixed.hap`: v2.2.1 seeded PackageHap artifact.
- `crash_stack.txt`: observed buggy faultlogger.
- `script.py`: hdc uitest trigger path.
- `check.py`: installs buggy HAP, starts/validates mock server, runs three trigger cycles by default, and checks for three target stacks.
- `check_fixed.py`: installs fixed HAP and verifies three repeated trigger cycles produce no new Harmshelf faultlogger.
- `mock_server.py`: deterministic local Audiobookshelf mock server for the seeded login.
- `harmonyos_sdk.txt`: emulator and SDK details.

## Validation Commands

```powershell
python check.py 127.0.0.1:5555 3
python check_fixed.py 127.0.0.1:5555 3
```

Expected results:

- `check.py` prints `REPRODUCED_3_OF_3`.
- `check_fixed.py` prints `FIXED_NEGATIVE_PASSED`.

Trigger difficulty is `medium`: several playback UI steps plus a short wait are required, but no startup crash, special hardware, long-running state, or random timing is involved. The mock server, seed, unsigned HAP, and SDK/build details are recorded as verification risk rather than trigger difficulty.
