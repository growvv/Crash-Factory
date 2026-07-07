from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time


HOST = "0.0.0.0"
PORT = 18190
TOTAL = 200 * 1024 * 1024
CHUNK = 32 * 1024
DELAY = 0.10


class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self._headers()

    def do_GET(self):
        if self.path not in ("/download.html", "/"):
            self.send_response(404)
            self.end_headers()
            return
        self._headers()
        block = b"C" * CHUNK
        sent = 0
        while sent < TOTAL:
            try:
                self.wfile.write(block)
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                break
            sent += len(block)
            time.sleep(DELAY)

    def _headers(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Disposition", "attachment; filename=linys-issue76-download.bin")
        self.send_header("Content-Length", str(TOTAL))
        self.end_headers()

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Linys issue76 attachment-html server listening on {HOST}:{PORT}", flush=True)
    server.serve_forever()
