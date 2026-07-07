from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time


HOST = "0.0.0.0"
PORT = 18188
TOTAL = 200 * 1024 * 1024
CHUNK = 32 * 1024
DELAY = 0.10


class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        if self.path in ("/slow.bin", "/download.html"):
            self._bin_headers()
        else:
            self._html_headers()

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._html_headers()
            self.wfile.write(
                b"""<!doctype html>
<html>
<head><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="font-family:sans-serif;padding:40px">
<h1>LinysBrowser issue 76 download fixture</h1>
<a id="download" href="/slow.bin" download="linys-issue76-slow.bin"
   style="font-size:28px">Download slow fixture</a>
</body>
</html>"""
            )
            return

        if self.path == "/download.html":
            self._bin_headers()
            self._stream_body()
            return

        if self.path != "/slow.bin":
            self.send_response(404)
            self.end_headers()
            return

        self._bin_headers()
        self._stream_body()

    def _stream_body(self):
        # Send a visible first burst so ArkWeb's download listener observes the
        # response quickly, then slow down to keep the task unfinished.
        burst = b"B" * CHUNK
        for _ in range(16):
            try:
                self.wfile.write(burst)
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                return

        sent = 16 * CHUNK
        block = b"A" * CHUNK
        while sent < TOTAL:
            try:
                self.wfile.write(block)
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                break
            sent += len(block)
            time.sleep(DELAY)

    def _html_headers(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()

    def _bin_headers(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Disposition", "attachment; filename=linys-issue76-slow.bin")
        self.send_header("Content-Length", str(TOTAL))
        self.end_headers()

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Linys click download server listening on {HOST}:{PORT}", flush=True)
    server.serve_forever()
