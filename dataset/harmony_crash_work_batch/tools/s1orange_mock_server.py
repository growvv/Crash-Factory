#!/usr/bin/env python3
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


TID = "2244111"
FID = "75"
TOTAL_COUNT = 120
PAGE_SIZE = 40
BASE_TS = 1780980000


def make_mobile_post(position: int) -> dict:
    pid = 100000 + position
    return {
        "pid": str(pid),
        "tid": TID,
        "first": "1" if position == 1 else "0",
        "author": f"CodexUser{position % 7}",
        "authorid": str(1000 + position % 7),
        "dateline": "now",
        "dbdateline": str(BASE_TS + position),
        "message": f"Codex S1 mock post {position}. This page is intentionally long enough for list rendering.",
        "anonymous": "0",
        "attachment": "0",
        "status": "0",
        "username": f"CodexUser{position % 7}",
        "adminid": "0",
        "groupid": "10",
        "memberstatus": "0",
        "number": str(position),
        "position": str(position),
    }


def make_app_post(position: int) -> dict:
    pid = 100000 + position
    return {
        "pid": pid,
        "fid": int(FID),
        "tid": int(TID),
        "author": f"CodexUser{position % 7}",
        "authorid": 1000 + position % 7,
        "dateline": BASE_TS + position,
        "message": f"Codex S1 mock post {position}. Use horizontal page changes without vertical browsing.",
        "status": 0,
        "blocked": False,
        "e": 0,
        "customstatus": "",
        "grouptitle": "",
        "gorupid": 10,
        "avatarurl": "",
    }


def page_bounds(page: int) -> tuple[int, int]:
    page = max(1, min(3, page))
    start = (page - 1) * PAGE_SIZE + 1
    end = min(TOTAL_COUNT, start + PAGE_SIZE - 1)
    return start, end


def forum_wrapper(variables: dict) -> dict:
    variables.setdefault("member_uid", "0")
    variables.setdefault("notice", {})
    return {
        "Variables": variables,
        "Message": {"messageval": "", "messagestr": ""},
    }


def thread_variables(page: int) -> dict:
    start, end = page_bounds(page)
    posts = [make_mobile_post(i) for i in range(start, end + 1)]
    return {
        "postlist": posts,
        "thread": {
            "tid": TID,
            "fid": FID,
            "subject": "Codex S1 Mock Thread",
            "authorid": "1001",
            "replies": str(TOTAL_COUNT - 1),
        },
        "comments": {},
    }


def app_thread_page(page: int) -> dict:
    start, end = page_bounds(page)
    return {
        "success": True,
        "message": "",
        "code": 0,
        "data": {
            "webpageurl": "",
            "totalCount": TOTAL_COUNT,
            "pageNo": page,
            "pageSize": PAGE_SIZE,
            "list": [make_app_post(i) for i in range(start, end + 1)],
        },
    }


class Handler(BaseHTTPRequestHandler):
    def _json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _text(self, body: str, status: int = 200, content_type: str = "text/html; charset=utf-8") -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        print(f"GET {self.path}", flush=True)

        if parsed.path == "/2b/api/mobile/index.php":
            module = qs.get("module", [""])[0]
            if module == "forumindex":
                self._json(forum_wrapper({
                    "forumlist": [{
                        "description": "Mock forum for S1 validation",
                        "fid": FID,
                        "name": "Codex Mock Forum",
                        "posts": str(TOTAL_COUNT),
                        "threads": "1",
                        "threadcount": "1",
                        "todayposts": "1",
                    }],
                }))
                return
            if module == "forumdisplay":
                self._json(forum_wrapper({
                    "forum_threadlist": [],
                    "forum": {
                        "description": "Mock forum for S1 validation",
                        "fid": FID,
                        "name": "Codex Mock Forum",
                        "posts": str(TOTAL_COUNT),
                        "threads": "1",
                        "todayposts": "1",
                    },
                }))
                return
            if module == "viewthread":
                page = int(qs.get("page", ["1"])[0] or "1")
                self._json(forum_wrapper(thread_variables(page)))
                return

        if parsed.path.startswith("/2b/thread-") or parsed.path.startswith("/2b/forum.php"):
            self._text("<html><body>Codex S1 mock page</body></html>")
            return

        if parsed.path.startswith("/avatar/") or parsed.path.startswith("/image/") or parsed.path.startswith("/2b/static/"):
            self._text("", 404, "text/plain; charset=utf-8")
            return

        self._text("not found", 404, "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(length).decode("utf-8", errors="replace")
        fields = parse_qs(body)
        print(f"POST {self.path} {body}", flush=True)

        if parsed.path == "/2b/api/app/thread/page":
            page = int(fields.get("pageNo", ["1"])[0] or "1")
            self._json(app_thread_page(page))
            return

        self._text("not found", 404, "text/plain; charset=utf-8")

    def log_message(self, fmt: str, *args) -> None:
        return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=18192)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"S1-Orange mock server listening on {args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
