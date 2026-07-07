#!/usr/bin/env python3
import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
)


NOW_MS = 1762800000000


def metadata(description):
    return {
        "title": "Null Description Book",
        "titleIgnorePrefix": "Null Description Book",
        "subtitle": None,
        "authorName": "Codex Author",
        "authorNameLF": "Author, Codex",
        "narratorName": "Codex Narrator",
        "seriesName": "",
        "genres": [],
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


def library_item(description=None):
    return {
        "id": "item-null-description",
        "ino": "ino1",
        "oldLibraryItemId": None,
        "libraryId": "lib1",
        "folderId": "folder1",
        "path": "/codex/null-description",
        "relPath": "null-description",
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
            "id": "media1",
            "libraryItemId": "item-null-description",
            "metadata": metadata(description),
            "coverPath": "/metadata/items/item-null-description/cover.jpg",
            "tags": [],
            "audioFiles": [],
            "chapters": [
                {"id": 0, "start": 0, "end": 1, "title": "Chapter 1"}
            ],
            "episodes": [],
            "duration": 1,
            "size": 1,
            "tracks": [
                {
                    "index": 1,
                    "startOffset": 0,
                    "duration": 1,
                    "title": "Chapter 1",
                    "contentUrl": "/api/items/item-null-description/file/audio.mp3",
                    "mimeType": "audio/mpeg",
                    "codec": "mp3",
                    "metadata": {
                        "filename": "chapter.mp3",
                        "ext": ".mp3",
                        "path": "/codex/chapter.mp3",
                        "relPath": "chapter.mp3",
                        "size": 1,
                        "mtimeMs": NOW_MS,
                        "ctimeMs": NOW_MS,
                        "birthtimeMs": NOW_MS,
                    },
                }
            ],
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


def json_response(path):
    if path == "/login":
        return {"user": USER}
    if path == "/healthcheck":
        return {"ok": True}
    if path == "/api/me":
        return USER
    if path == "/api/libraries":
        return {"libraries": [LIBRARY]}
    if path == "/api/libraries/lib1/items":
        item = library_item("")
        return {"results": [item], "total": 1, "limit": 1, "page": 0}
    if path == "/api/libraries/lib1/personalized":
        item = library_item("")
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
    if path == "/api/items/item-null-description":
        return library_item(None)
    if path == "/api/libraries/lib1/series":
        return {"results": [], "total": 0, "limit": 0, "page": 0}
    if path == "/api/libraries/lib1/collections":
        return {"results": [], "total": 0, "limit": 0, "page": 0}
    if path == "/api/libraries/lib1/authors":
        return {"authors": []}
    if path == "/api/libraries/lib1/playlists":
        return {"results": [], "total": 0, "limit": 0, "page": 0}
    return {}


class Handler(BaseHTTPRequestHandler):
    server_version = "HarmshelfEmptyDescriptionMock/1.0"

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
    server = ReuseThreadingHTTPServer(("0.0.0.0", 18083), Handler)
    print("Harmshelf empty-description mock listening on 0.0.0.0:18083", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
