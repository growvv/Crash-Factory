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
            "serverVersion": "codex-metadata-mock",
            "openSubsonic": True,
        }
    }
    payload["subsonic-response"].update(extra)
    return payload


ALBUM = {
    "id": "album-missing-track",
    "parent": "artist1",
    "isDir": True,
    "title": "Missing Track Album",
    "name": "Missing Track Album",
    "album": "Missing Track Album",
    "artist": "Codex Artist",
    "coverArt": "cover1",
    "duration": 1,
    "created": "2026-01-01T00:00:00Z",
    "artistId": "artist1",
    "songCount": 1,
    "isVideo": False,
}


SONG_WITHOUT_TRACK = {
    "id": "song-missing-track",
    "parent": "album-missing-track",
    "isDir": False,
    "title": "Song Without Track",
    "album": "Missing Track Album",
    "artist": "Codex Artist",
    "coverArt": "cover1",
    "size": 1,
    "contentType": "audio/mpeg",
    "suffix": "mp3",
    "duration": 1,
    "bitRate": 128,
    "path": "codex/song.mp3",
    "discNumber": 1,
    "created": "2026-01-01T00:00:00Z",
    "albumId": "album-missing-track",
    "artistId": "artist1",
    "type": "music",
    "isVideo": False,
}


ARTIST = {
    "id": "artist1",
    "name": "Codex Artist",
    "coverArt": "cover1",
    "albumCount": 1,
    "artistImageUrl": "",
}


def route_payload(path):
    if path == "/rest/ping":
        return ok_response({})
    if path == "/rest/getIndexes":
        return ok_response({"indexes": {"ignoredArticles": "", "index": [{"name": "C", "artist": [ARTIST]}]}})
    if path == "/rest/getArtistInfo":
        return ok_response({"artistInfo": {"biography": "metadata mock", "similarArtist": []}})
    if path == "/rest/getArtist":
        artist = dict(ARTIST)
        artist["album"] = [ALBUM]
        return ok_response({"artist": artist})
    if path == "/rest/getAlbum":
        album = dict(ALBUM)
        album["song"] = [SONG_WITHOUT_TRACK]
        return ok_response({"album": album})
    if path == "/rest/getPlaylists":
        return ok_response({"playlists": {"playlist": []}})
    if path == "/rest/getStarred":
        return ok_response({"starred": {}})
    if path in {"/rest/getGenres", "/rest/getLyricsBySongId"}:
        return ok_response({})
    return ok_response({})


class Handler(BaseHTTPRequestHandler):
    server_version = "HarmonicMetadataMock/1.0"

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
    server = ThreadingHTTPServer(("0.0.0.0", 18082), Handler)
    print("Harmonic metadata mock listening on 0.0.0.0:18082", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
