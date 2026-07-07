#!/usr/bin/env python3
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


def payload_for(path):
    if path == "/inner/version":
        return {"code": 200, "version": "codex-cloudmusic-mock"}
    if path == "/login/status":
        return {
            "code": 200,
            "data": {
                "account": {"id": 0, "vipType": 0},
                "profile": {"userId": 0, "nickname": "Codex", "avatarUrl": ""},
            },
            "profile": None,
        }
    if path == "/likelist":
        return {"code": 200, "ids": []}
    if path == "/toplist":
        return {"code": 200, "list": []}
    if path == "/personalized":
        return {"code": 200, "result": []}
    if path == "/recommend/songs":
        return {"code": 200, "data": {"dailySongs": []}}
    return {"code": 200}


class Handler(BaseHTTPRequestHandler):
    server_version = "CloudMusicApiMock/1.0"

    def do_GET(self):
        self.handle_any()

    def do_POST(self):
        self.handle_any()

    def handle_any(self):
        parsed = urlparse(self.path)
        body = json.dumps(payload_for(parsed.path), ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args), flush=True)


def main():
    server = ThreadingHTTPServer(("0.0.0.0", 18084), Handler)
    print("CloudMusic API mock listening on 0.0.0.0:18084", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
