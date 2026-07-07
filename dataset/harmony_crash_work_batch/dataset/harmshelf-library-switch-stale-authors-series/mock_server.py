#!/usr/bin/env python3
import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
)

NOW_MS = 1762800000000


def library(library_id, name, order):
    return {
        "id": library_id,
        "name": name,
        "folders": [],
        "displayOrder": order,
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


LIB1 = library("lib1", "Codex Large Library", 0)
LIB2 = library("lib2", "Codex Small Library", 1)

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
    "librariesAccessible": ["lib1", "lib2"],
    "itemTagsAccessible": [],
}


def metadata(item_id, title):
    return {
        "title": title,
        "titleIgnorePrefix": title,
        "subtitle": None,
        "authorName": "Codex Author",
        "authorNameLF": "Author, Codex",
        "narratorName": "Codex Narrator",
        "seriesName": "Codex Series",
        "genres": [],
        "publishedYear": "2026",
        "publishedDate": None,
        "publisher": None,
        "description": "Library switch fixture item " + item_id,
        "isbn": None,
        "asin": None,
        "language": "en",
        "explicit": False,
        "abridged": False,
    }


def audio_file(item_id):
    return {
        "index": 1,
        "ino": "ino-" + item_id,
        "metadata": {
            "filename": item_id + ".mp3",
            "ext": ".mp3",
            "path": "/codex/" + item_id + ".mp3",
            "relPath": item_id + ".mp3",
            "size": 1,
            "mtimeMs": NOW_MS,
            "ctimeMs": NOW_MS,
            "birthtimeMs": NOW_MS,
        },
        "addedAt": NOW_MS,
        "updatedAt": NOW_MS,
        "trackNumFromMeta": None,
        "discNumFromMeta": None,
        "trackNumFromFilename": 1,
        "discNumFromFilename": None,
        "manuallyVerified": True,
        "exclude": False,
        "error": None,
        "format": "mp3",
        "duration": 60,
        "bitRate": 64000,
        "language": "en",
        "codec": "mp3",
        "timeBase": "1/1000",
        "channels": 2,
        "channelLayout": "stereo",
        "chapters": [],
        "embeddedCoverArt": None,
        "metaTags": {},
        "mimeType": "audio/mpeg",
    }


def track(item_id):
    return {
        "index": 1,
        "startOffset": 0,
        "duration": 60,
        "title": "Chapter 1",
        "contentUrl": "/api/items/" + item_id + "/file/audio.mp3",
        "mimeType": "audio/mpeg",
        "codec": "mp3",
        "metadata": audio_file(item_id)["metadata"],
    }


def item(item_id, library_id, title):
    return {
        "id": item_id,
        "ino": "ino-" + item_id,
        "oldLibraryItemId": None,
        "libraryId": library_id,
        "folderId": "folder-" + library_id,
        "path": "/codex/" + library_id + "/" + item_id,
        "relPath": item_id,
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
        "size": 1,
        "media": {
            "id": "media-" + item_id,
            "libraryItemId": item_id,
            "metadata": metadata(item_id, title),
            "coverPath": "/metadata/items/" + item_id + "/cover.jpg",
            "tags": [],
            "audioFiles": [audio_file(item_id)],
            "chapters": [{"id": 0, "start": 0, "end": 60, "title": "Chapter 1"}],
            "episodes": [],
            "duration": 60,
            "size": 1,
            "tracks": [track(item_id)],
            "ebookFile": None,
        },
    }


LIB1_ITEMS = [item(f"lib1-item-{index}", "lib1", f"Large Book {index}") for index in range(1, 9)]
LIB2_ITEMS = []


def progress(item_id):
    return {
        "id": "progress-" + item_id,
        "libraryItemId": item_id,
        "episodeId": "",
        "duration": 60,
        "progress": 0.1,
        "currentTime": 6,
        "isFinished": False,
        "hideFromContinueListening": False,
        "lastUpdate": NOW_MS,
        "startedAt": NOW_MS,
        "finishedAt": None,
    }


def author(author_id, name, count):
    return {
        "id": author_id,
        "asin": None,
        "name": name,
        "description": None,
        "imagePath": None,
        "addedAt": NOW_MS,
        "updatedAt": NOW_MS,
        "numBooks": count,
    }


def series(series_id, name, books):
    return {
        "id": series_id,
        "name": name,
        "nameIgnorePrefix": name,
        "nameIgnorePrefixSort": name,
        "type": "series",
        "books": books,
        "addedAt": NOW_MS,
        "totalDuration": 60 * len(books),
    }


def item_by_id(item_id):
    for candidate in LIB1_ITEMS + LIB2_ITEMS:
        if candidate["id"] == item_id:
            return candidate
    return None


def items_for_library(library_id):
    return LIB1_ITEMS if library_id == "lib1" else LIB2_ITEMS


def json_response(path):
    if path == "/login":
        return {"user": USER}
    if path == "/healthcheck":
        return {"ok": True}
    if path == "/api/me":
        return USER
    if path == "/api/libraries":
        return {"libraries": [LIB1, LIB2]}
    if path in ("/api/libraries/lib1/items", "/api/libraries/lib2/items"):
        library_id = path.split("/")[3]
        items = items_for_library(library_id)
        return {"results": items, "total": len(items), "limit": len(items), "page": 0}
    if path == "/api/libraries/lib1/authors":
        return {"authors": [author("author-1", "Large Author 1", 4), author("author-2", "Large Author 2", 4)]}
    if path == "/api/libraries/lib2/authors":
        return {"authors": []}
    if path == "/api/libraries/lib1/series":
        return {"results": [series("series-large", "Large Series", LIB1_ITEMS[:4])], "total": 1, "limit": 1, "page": 0}
    if path == "/api/libraries/lib2/series":
        return {"results": [], "total": 0, "limit": 0, "page": 0}
    if path.endswith("/personalized"):
        library_id = path.split("/")[3]
        items = items_for_library(library_id)
        return [
            {
                "id": "recently-added",
                "label": "Recently Added",
                "labelStringKey": "recently-added",
                "type": "book",
                "entities": items[:3],
                "category": "latest",
            }
        ]
    if path.startswith("/api/me/progress/"):
        return progress(path.rsplit("/", 1)[-1])
    if path.startswith("/api/items/"):
        item_id = path.split("/")[3]
        candidate = item_by_id(item_id)
        if candidate is not None:
            return candidate
    return {}


class Handler(BaseHTTPRequestHandler):
    server_version = "HarmshelfLibrarySwitchMock/1.0"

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
        if parsed.path.endswith("/cover") or parsed.path.endswith(".jpg") or parsed.path.endswith(".png"):
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(ONE_PIXEL_PNG)))
            self.end_headers()
            self.wfile.write(ONE_PIXEL_PNG)
            return
        payload = json.dumps(json_response(parsed.path), ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        return


class ReuseThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def main():
    server = ReuseThreadingHTTPServer(("0.0.0.0", 18087), Handler)
    print("Harmshelf library-switch mock listening on 0.0.0.0:18087", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
