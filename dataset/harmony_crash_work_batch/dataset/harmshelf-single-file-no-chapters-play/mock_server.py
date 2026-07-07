#!/usr/bin/env python3
import base64
import json
import math
import struct
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


PORT = 18088
NOW_MS = 1762800000000
ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
)


def make_wav(duration_sec=2, sample_rate=8000):
    frames = []
    for index in range(duration_sec * sample_rate):
        value = int(12000 * math.sin(2 * math.pi * 440 * index / sample_rate))
        frames.append(struct.pack("<h", value))
    pcm = b"".join(frames)
    header = (
        b"RIFF"
        + struct.pack("<I", 36 + len(pcm))
        + b"WAVEfmt "
        + struct.pack("<IHHIIHH", 16, 1, 1, sample_rate, sample_rate * 2, 2, 16)
        + b"data"
        + struct.pack("<I", len(pcm))
    )
    return header + pcm


AUDIO_WAV = make_wav()


def metadata():
    return {
        "title": "Single File Book",
        "titleIgnorePrefix": "Single File Book",
        "subtitle": None,
        "authorName": "Codex Author",
        "authorNameLF": "Author, Codex",
        "narratorName": "Codex Narrator",
        "seriesName": "",
        "genres": ["Test"],
        "publishedYear": "2026",
        "publishedDate": None,
        "publisher": None,
        "description": "A deterministic single-file audiobook without chapter metadata.",
        "isbn": None,
        "asin": None,
        "language": "en",
        "explicit": False,
        "authors": [{"id": "author1", "name": "Codex Author", "numBooks": 1}],
        "narrators": ["Codex Narrator"],
    }


def track():
    return {
        "index": 1,
        "startOffset": 0,
        "duration": 2,
        "title": "Single File Audio",
        "contentUrl": "/api/items/item-single-file/file/audio.wav",
        "mimeType": "audio/wav",
        "codec": "wav",
        "metadata": {
            "filename": "single-file.wav",
            "ext": ".wav",
            "path": "/codex/single-file.wav",
            "relPath": "single-file.wav",
            "size": len(AUDIO_WAV),
            "mtimeMs": NOW_MS,
            "ctimeMs": NOW_MS,
            "birthtimeMs": NOW_MS,
        },
    }


def audio_file():
    return {
        "index": 1,
        "ino": "ino-audio-single",
        "metadata": track()["metadata"],
        "addedAt": NOW_MS,
        "updatedAt": NOW_MS,
        "trackNumFromMeta": None,
        "discNumFromMeta": None,
        "trackNumFromFilename": 1,
        "discNumFromFilename": None,
        "manuallyVerified": False,
        "exclude": False,
        "error": None,
        "format": "WAV",
        "duration": 2,
        "bitRate": 128000,
        "language": "en",
        "codec": "wav",
        "timeBase": "1/8000",
        "channels": 1,
        "channelLayout": "mono",
        "chapters": [],
        "embeddedCoverArt": None,
        "metaTags": {},
        "mimeType": "audio/wav",
    }


def library_item():
    return {
        "id": "item-single-file",
        "ino": "ino-single-file",
        "oldLibraryItemId": None,
        "libraryId": "lib1",
        "folderId": "folder1",
        "path": "/codex/single-file",
        "relPath": "single-file",
        "isFile": True,
        "mtimeMs": NOW_MS,
        "ctimeMs": NOW_MS,
        "birthtimeMs": NOW_MS,
        "addedAt": NOW_MS,
        "updatedAt": NOW_MS,
        "isMissing": False,
        "isInvalid": False,
        "mediaType": "book",
        "numFiles": 1,
        "size": len(AUDIO_WAV),
        "media": {
            "id": "media-single-file",
            "libraryItemId": "item-single-file",
            "metadata": metadata(),
            "coverPath": "/metadata/items/item-single-file/cover.jpg",
            "tags": [],
            "audioFiles": [audio_file()],
            "chapters": [],
            "episodes": [],
            "duration": 2,
            "size": len(AUDIO_WAV),
            "tracks": [track()],
            "ebookFile": None,
        },
    }


LIBRARY = {
    "id": "lib1",
    "name": "Codex Single File Library",
    "folders": [],
    "displayOrder": 0,
    "icon": "audiobook",
    "mediaType": "book",
    "provider": "filesystem",
    "settings": {
        "coverAspectRatio": 1,
        "disableWatcher": True,
        "skipMatchingMediaWithAsin": False,
        "skipMatchingMediaWithIsbn": False,
        "autoScanCronExpression": None,
    },
    "createdAt": NOW_MS,
    "lastUpdate": NOW_MS,
}


USER = {
    "id": "user1",
    "username": "codex",
    "type": "root",
    "token": "codex-token",
    "mediaProgress": [],
    "seriesHideFromContinueListening": [],
    "bookmarks": [],
    "isActive": True,
    "isLocked": False,
    "lastSeen": NOW_MS,
    "createdAt": NOW_MS,
    "permissions": {
        "download": True,
        "update": True,
        "delete": True,
        "upload": True,
        "accessAllLibraries": True,
        "accessAllTags": True,
        "accessExplicitContent": True,
    },
    "librariesAccessible": ["lib1"],
    "itemTagsAccessible": [],
}


def play_item():
    item = library_item()
    return {
        "id": "session-single-file",
        "userId": "user1",
        "libraryId": "lib1",
        "libraryItemId": item["id"],
        "bookId": item["id"],
        "episodeId": None,
        "mediaType": "book",
        "mediaMetadata": item["media"]["metadata"],
        "chapters": [],
        "displayTitle": "Single File Book",
        "displayAuthor": "Codex Author",
        "coverPath": item["media"]["coverPath"],
        "duration": 2,
        "playMethod": 0,
        "mediaPlayer": "avPlayer",
        "deviceInfo": {
            "id": "mock-device",
            "userId": "user1",
            "deviceName": "Codex Emulator",
            "clientName": "Harmshelf",
            "clientVersion": "2.2.3",
        },
        "serverVersion": "2.0.0",
        "date": "2026-06-09",
        "dayOfWeek": "Tuesday",
        "timeListening": 0,
        "startTime": 0,
        "currentTime": 0,
        "startedAt": NOW_MS,
        "updatedAt": NOW_MS,
        "audioTracks": [track()],
        "videoTrack": None,
        "libraryItem": item,
    }


def json_response(path):
    item = library_item()
    if path in {"/login", "/healthcheck", "/logout"}:
        return {"user": USER, "ok": True}
    if path == "/api/me":
        return USER
    if path == "/api/libraries":
        return {"libraries": [LIBRARY]}
    if path == "/api/libraries/lib1/items":
        return {"results": [item], "total": 1, "limit": 1, "page": 0}
    if path == "/api/libraries/lib1/items?filter=progress.aW4tcHJvZ3Jlc3M%3D":
        return {"results": [], "total": 0, "limit": 0, "page": 0}
    if path == "/api/libraries/lib1/items?filter=progress.ZmluaXNoZWQ%3D":
        return {"results": [], "total": 0, "limit": 0, "page": 0}
    if path == "/api/libraries/lib1/personalized":
        return [
            {
                "id": "recently-added",
                "label": "Recently Added",
                "labelStringKey": "recently-added",
                "type": "book",
                "entities": [item],
                "category": "latest",
            }
        ]
    if path == "/api/libraries/lib1/playlists":
        return {"results": [], "total": 0, "limit": 0, "page": 0}
    if path == "/api/libraries/lib1/authors":
        return {"authors": [], "total": 0}
    if path == "/api/libraries/lib1/series":
        return {"results": [], "total": 0}
    if path == "/api/libraries/lib1/collections":
        return {"results": [], "total": 0}
    if path == "/api/items/item-single-file":
        return item
    if path == "/api/items/item-single-file/play":
        return play_item()
    if path == "/api/me/progress/item-single-file":
        return {
            "id": "progress-single-file",
            "libraryItemId": "item-single-file",
            "episodeId": None,
            "duration": 2,
            "progress": 0,
            "currentTime": 0,
            "isFinished": False,
            "hideFromContinueListening": False,
            "lastUpdate": NOW_MS,
            "startedAt": NOW_MS,
            "finishedAt": None,
        }
    if path.startswith("/api/session/session-single-file"):
        return {"ok": True}
    return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def record_request(self):
        with open("mock_requests.log", "a", encoding="utf-8") as fh:
            fh.write(f"{self.command} {self.path}\n")

    def _send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_binary(self, body, content_type):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _handle(self):
        self.record_request()
        parsed = urlparse(self.path)
        path = parsed.path
        full_path = path + (("?" + parsed.query) if parsed.query else "")
        if path.endswith("/cover") or "/cover" in path:
            self._send_binary(ONE_PIXEL_PNG, "image/png")
            return
        if path == "/api/items/item-single-file/file/audio.wav":
            self._send_binary(AUDIO_WAV, "audio/wav")
            return
        data = json_response(full_path)
        if data is None:
            data = json_response(path)
        if data is None:
            self._send_json({"error": "not found", "path": full_path}, status=404)
            return
        self._send_json(data)

    def do_GET(self):
        self._handle()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length:
            self.rfile.read(length)
        self._handle()

    def do_PATCH(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length:
            self.rfile.read(length)
        self._handle()


class ReuseServer(ThreadingHTTPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    server = ReuseServer(("127.0.0.1", PORT), Handler)
    print(f"Harmshelf single-file mock server listening on http://127.0.0.1:{PORT}", flush=True)
    server.serve_forever()
