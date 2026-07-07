#!/usr/bin/env python3
import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
)


def ok_response(extra):
    payload = {
        "subsonic-response": {
            "status": "ok",
            "version": "1.16.1",
            "type": "navidrome",
            "serverVersion": "codex-mock",
            "openSubsonic": True,
        }
    }
    payload["subsonic-response"].update(extra)
    return payload


ALBUM = {
    "id": "album1",
    "parent": "artist1",
    "isDir": True,
    "title": "Codex Album",
    "name": "Codex Album",
    "album": "Codex Album",
    "artist": "Codex Artist",
    "year": 2026,
    "genre": "Test",
    "coverArt": "cover1",
    "duration": 1,
    "created": "2026-01-01T00:00:00Z",
    "artistId": "artist1",
    "songCount": 1,
    "isVideo": False,
    "bpm": 0,
    "comment": "",
    "sortName": "",
    "mediaType": "music",
    "musicBrainzId": "",
    "genres": [],
    "replayGain": {},
    "channelCount": 2,
    "samplingRate": 44100,
}


ALBUMS = []
for i in range(1, 1):
    album = dict(ALBUM)
    album["id"] = f"album{i}"
    album["title"] = f"Codex Album {i}"
    album["name"] = f"Codex Album {i}"
    album["album"] = f"Codex Album {i}"
    album["coverArt"] = f"cover{i}"
    ALBUMS.append(album)

SONG = {
    "id": "song1",
    "parent": "album1",
    "isDir": False,
    "title": "Codex Song",
    "album": "Codex Album",
    "artist": "Codex Artist",
    "track": 1,
    "year": 2026,
    "genre": "Test",
    "coverArt": "cover1",
    "size": 1,
    "contentType": "audio/mpeg",
    "suffix": "mp3",
    "duration": 1,
    "bitRate": 128,
    "path": "codex/song.mp3",
    "discNumber": 1,
    "created": "2026-01-01T00:00:00Z",
    "albumId": "album1",
    "artistId": "artist1",
    "type": "music",
    "isVideo": False,
    "bpm": 0,
    "comment": "",
    "sortName": "",
    "mediaType": "music",
    "musicBrainzId": "",
    "genres": [],
    "replayGain": {"trackPeak": 0, "albumPeak": 0},
    "channelCount": 2,
    "samplingRate": 44100,
}

ARTIST = {
    "id": "artist1",
    "name": "Codex Artist",
    "coverArt": "cover1",
    "albumCount": len(ALBUMS),
    "artistImageUrl": "",
}


def route_payload(path):
    if path == "/rest/ping":
      return ok_response({})
    if path == "/rest/getIndexes":
        return ok_response({"indexes": {"ignoredArticles": "", "index": [{"name": "C", "artist": [ARTIST]}]}})
    if path == "/rest/getArtistInfo":
        return ok_response({
            "artistInfo": {
                "biography": "A deterministic artist used to exercise Harmonic's artist detail route.",
                "musicBrainzId": "",
                "lastFmUrl": "",
                "smallImageUrl": "",
                "mediumImageUrl": "",
                "largeImageUrl": "",
                "similarArtist": [],
            }
        })
    if path == "/rest/getArtist":
        artist = dict(ARTIST)
        artist["album"] = ALBUMS
        return ok_response({"artist": artist})
    if path == "/rest/getAlbum":
        album = dict(ALBUMS[0] if ALBUMS else ALBUM)
        album["song"] = [SONG]
        return ok_response({"album": album})
    if path == "/rest/getPlaylists":
        return ok_response({"playlists": {"playlist": []}})
    if path == "/rest/getStarred":
        return ok_response({"starred": {}})
    if path in {"/rest/getGenres", "/rest/getLyricsBySongId"}:
        return ok_response({})
    return ok_response({})


class Handler(BaseHTTPRequestHandler):
    server_version = "HarmonicCodexMock/1.0"

    def do_GET(self):
        self.handle_any()

    def do_POST(self):
        self.handle_any()

    def handle_any(self):
        parsed = urlparse(self.path)
        if parsed.path == "/rest/getCoverArt":
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(ONE_PIXEL_PNG)))
            self.end_headers()
            self.wfile.write(ONE_PIXEL_PNG)
            return

        payload = json.dumps(route_payload(parsed.path), ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args), flush=True)


def main():
    server = ThreadingHTTPServer(("0.0.0.0", 18081), Handler)
    print("Harmonic mock server listening on 0.0.0.0:18081", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
