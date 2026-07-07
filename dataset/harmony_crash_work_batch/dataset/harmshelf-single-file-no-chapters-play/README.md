# Harmshelf Single-File No-Chapters Playback

- App: Harmshelf (`com.shanyan.harmshelf`)
- Repo: `https://github.com/shanyan-wcx/Harmshelf`
- Buggy boundary: parent `95ee580b01c7916ce4f36d50a2ebfeaac2981c43`
- Fixed boundary: `037c6e0a160453a55a3c13e25b9c98a6fd7f38f5`
- Environment: HarmonyOS 6.0.0.48 API 20 x86_64 emulator
- Trigger difficulty: `medium`
- Validation rounds: 3
- Quality: `pending`

The mock Audiobookshelf server returns one realistic audiobook item with one playable audio track and no chapter metadata. The buggy build starts playback, then crashes when the full player renders chapter UI and reads `chapters.length` while `chapters` is absent. The fixed build guards missing chapter metadata and falls back to `displayTitle`.

Run:

```powershell
python .\check.py 127.0.0.1:5555 3
python .\check_fixed.py 127.0.0.1:5555 3
```
