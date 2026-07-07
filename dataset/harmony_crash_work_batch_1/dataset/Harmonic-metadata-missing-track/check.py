#!/usr/bin/env python3
import base64
import json
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parent
META = json.loads((ROOT / "metadata.json").read_text(encoding="utf-8"))
PKG = META["package"]
MOCK_PORT = 18082
ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
)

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


def run(cmd, timeout=120, check=True):
    res = subprocess.run(
        cmd,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
    )
    if check and res.returncode != 0:
        raise RuntimeError("{}\n{}".format(" ".join(cmd), res.stdout))
    return res.stdout


def hdc(serial, *args, timeout=120, check=True):
    return run(["hdc", "-t", serial, *args], timeout=timeout, check=check)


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
        return


def mock_is_ready():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{MOCK_PORT}/rest/ping", timeout=2) as resp:
            body = resp.read().decode("utf-8", errors="replace")
        return "codex-metadata-mock" in body
    except Exception:
        return False


def start_mock():
    if mock_is_ready():
        return None
    try:
        server = ThreadingHTTPServer(("0.0.0.0", MOCK_PORT), Handler)
    except OSError as exc:
        raise RuntimeError(f"Port {MOCK_PORT} is busy but is not the Harmonic metadata mock") from exc
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    deadline = time.time() + 5
    while time.time() < deadline:
        if mock_is_ready():
            return server
        time.sleep(0.2)
    raise RuntimeError("Harmonic metadata mock did not become ready")


def matching_fault_names(serial):
    listing = hdc(serial, "shell", "ls -lt /data/log/faultlog/faultlogger 2>/dev/null", timeout=30, check=False)
    return [line.split()[-1] for line in listing.splitlines() if f"jscrash-{PKG}" in line]


def read_fault(serial, name):
    return hdc(serial, "shell", f"cat /data/log/faultlog/faultlogger/{name}", timeout=60, check=False)


def install(serial):
    hap = ROOT / META["buggy_hap"]
    if not hap.exists():
        raise FileNotFoundError(hap)
    hdc(serial, "shell", f"aa force-stop {PKG}", check=False)
    hdc(serial, "uninstall", PKG, timeout=60, check=False)
    out = hdc(serial, "install", "-r", str(hap), timeout=180, check=False)
    if "successfully" not in out.lower() and "success" not in out.lower():
        raise RuntimeError(out)


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    server = start_mock()
    try:
        install(serial)
        before = set(matching_fault_names(serial))
        script_out = run([sys.executable, str(ROOT / "script.py"), serial, "1"], timeout=140, check=False)
        (ROOT / "last_script_output.txt").write_text(script_out, encoding="utf-8", errors="replace")
        time.sleep(1.0)
        new_names = [name for name in matching_fault_names(serial) if name not in before]
        if not new_names:
            print("NOT_REPRODUCED")
            print("No new matching faultlogger entry was created")
            sys.exit(1)
        text = ""
        fault_name = ""
        for name in new_names:
            candidate = read_fault(serial, name)
            missing = [sig for sig in META["signatures"] if sig not in candidate]
            if not missing:
                text = candidate
                fault_name = name
                break
        if not text:
            newest = new_names[0]
            text = read_fault(serial, newest)
            (ROOT / "last_faultlogger.txt").write_text(text, encoding="utf-8", errors="replace")
            print("NOT_REPRODUCED")
            print("New faultlogger entries existed, but none matched all signatures:", new_names)
            sys.exit(1)
        (ROOT / "last_faultlogger.txt").write_text(text, encoding="utf-8", errors="replace")
        print("REPRODUCED")
        print("Faultlogger:", fault_name)
    finally:
        if server is not None:
            server.shutdown()


if __name__ == "__main__":
    main()
