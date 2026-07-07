# Harmshelf Empty Description Detail Replace Crash

This sample targets `shanyan-wcx/Harmshelf` v2.0.2. The app starts normally and loads a deterministic mock Audiobookshelf server. It crashes only after opening a book detail page whose full item payload has `media.metadata.description: null`.

## Trigger

1. Start `mock_server.py` on port `18083`.
2. Install `buggy.hap`.
3. Launch `com.shanyan.harmshelf/EntryAbility`.
4. Tap the single mock book card.
5. The v2.0.2 detail page calls `description.replace(...)` on a null value and produces a `jscrash-com.shanyan.harmshelf` faultlogger entry.

## Fix Boundary

- Buggy: `v2.0.2` / `4b7f8ba0e8adebf874144f1f2944b8d9d0a09058` plus deterministic login seed.
- Fixed: `v2.0.3` / `5f6eae61074a52a16daa250d351c4a64201077a9` plus identical deterministic login seed.
- Specific fix: `a0145090d100b74b329a55fc8523b5ffdb53fb4a`, which changes `LibraryItemDetail.ets` to use `description ?? ""` before HTML cleanup.

## Difficulty

- Trigger difficulty: `simple`.
- Rationale: one business click after launch opens a detail page with a null introduction. This is not a startup crash. Build, mock, SDK, signing, and seed costs are listed as verification risk and do not change trigger difficulty.
- Quality: `very_good`.
- Strict validation: `check.py 127.0.0.1:5555 3` returned `REPRODUCED_3_OF_3`; `check_fixed.py 127.0.0.1:5555 3` returned `FIXED_NEGATIVE_PASSED`.

## Commands

```powershell
python .\script.py 127.0.0.1:5555 1
python .\check.py 127.0.0.1:5555 3
python .\check_fixed.py 127.0.0.1:5555 3
```
