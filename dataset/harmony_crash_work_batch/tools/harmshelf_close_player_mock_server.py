#!/usr/bin/env python3
import base64
import json
import math
import os
import struct
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
)

NOW_MS = 1762800000000


def make_wav(duration_sec=2, sample_rate=8000):
    frames = []
    for index in range(duration_sec * sample_rate):
        value = int(16000 * math.sin(2 * math.pi * 440 * index / sample_rate))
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
PORT = int(os.environ.get("HARMSHELF_MOCK_PORT", "18085"))
AUDIO_HEADER_DELAY = float(os.environ.get("HARMSHELF_AUDIO_HEADER_DELAY", "0"))
AUDIO_CHUNK_DELAY = float(os.environ.get("HARMSHELF_AUDIO_CHUNK_DELAY", "0"))
AUDIO_CHUNK_SIZE = int(os.environ.get("HARMSHELF_AUDIO_CHUNK_SIZE", "4096"))


def metadata(description="A short deterministic audiobook for close-player validation."):
    return {
        "title": "Close Player Book",
        "titleIgnorePrefix": "Close Player Book",
        "subtitle": None,
        "authorName": "Codex Author",
        "authorNameLF": "Author, Codex",
        "narratorName": "Codex Narrator",
        "seriesName": "",
        "genres": ["Test"],
        "publishedYear": "2026",
        "publishedDate": None,
        "publisher": None,
        "description": description,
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
        "title": "Chapter 1",
        "contentUrl": "/api/items/item-close-player/file/audio.wav",
        "mimeType": "audio/wav",
        "codec": "wav",
        "metadata": {
            "filename": "chapter.wav",
            "ext": ".wav",
            "path": "/codex/chapter.wav",
            "relPath": "chapter.wav",
            "size": len(AUDIO_WAV),
            "mtimeMs": NOW_MS,
            "ctimeMs": NOW_MS,
            "birthtimeMs": NOW_MS,
        },
    }


def audio_file():
    return {
        "index": 1,
        "ino": "ino-audio1",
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
        "id": "item-close-player",
        "ino": "ino-close-player",
        "oldLibraryItemId": None,
        "libraryId": "lib1",
        "folderId": "folder1",
        "path": "/codex/close-player",
        "relPath": "close-player",
        "isFile": False,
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
            "id": "media-close-player",
            "libraryItemId": "item-close-player",
            "metadata": metadata(),
            "coverPath": "/metadata/items/item-close-player/cover.jpg",
            "tags": [],
            "audioFiles": [audio_file()],
            "chapters": [{"id": 0, "start": 0, "end": 2, "title": "Chapter 1"}],
            "episodes": [],
            "duration": 2,
            "size": len(AUDIO_WAV),
            "tracks": [track()],
            "ebookFile": None,
        },
    }


LIBRARY = {
    "id": "lib1",
    "name": "Codex Books",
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
        "id": "session-close-player",
        "userId": "user1",
        "libraryId": "lib1",
        "libraryItemId": item["id"],
        "bookId": item["id"],
        "episodeId": None,
        "mediaType": "book",
        "mediaMetadata": item["media"]["metadata"],
        "chapters": item["media"]["chapters"],
        "displayTitle": "Close Player Book",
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
            "clientVersion": "2.2.x",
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
    if path == "/api/items/item-close-player":
        return item
    if path == "/api/items/item-close-player/play":
        return play_item()
    if path == "/api/me/progress/item-close-player":
        return {
            "id": "progress1",
            "libraryItemId": "item-close-player",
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
    if path in {"/api/libraries/lib1/series", "/api/libraries/lib1/collections",
                "/api/libraries/lib1/playlists"}:
        return {"results": [], "total": 0, "limit": 0, "page": 0}
    if path == "/api/libraries/lib1/authors":
        return {"authors": [{"id": "author1", "name": "Codex Author", "numBooks": 1}]}
    if path == "/api/me/listening-stats":
        return {"totalTime": 0, "items": {}, "days": {}, "dayOfWeek": {}, "today": 0, "recentSessions": []}
    return {}


class Handler(BaseHTTPRequestHandler):
    server_version = "HarmshelfClosePlayerMock/1.0"

    def do_GET(self):
        self.handle_any()

    def do_POST(self):
        self.handle_any()

    def do_PATCH(self):
        self.handle_any()

    def do_DELETE(self):
        self.handle_any()

    def handle_any(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path.endswith("/cover") or path.endswith(".jpg") or path.endswith(".png"):
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(ONE_PIXEL_PNG)))
            self.end_headers()
            self.wfile.write(ONE_PIXEL_PNG)
            return
        if path.endswith("/audio.wav"):
            if AUDIO_HEADER_DELAY > 0:
                time.sleep(AUDIO_HEADER_DELAY)
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(AUDIO_WAV)))
            self.end_headers()
            if AUDIO_CHUNK_DELAY > 0:
                for offset in range(0, len(AUDIO_WAV), AUDIO_CHUNK_SIZE):
                    self.wfile.write(AUDIO_WAV[offset:offset + AUDIO_CHUNK_SIZE])
                    self.wfile.flush()
                    time.sleep(AUDIO_CHUNK_DELAY)
            else:
                self.wfile.write(AUDIO_WAV)
            return
        payload = json.dumps(json_response(path), ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args), flush=True)


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Harmshelf close-player mock listening on 0.0.0.0:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
