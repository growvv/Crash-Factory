from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time


HOST = "0.0.0.0"
PORT = 18187
TOTAL = 200 * 1024 * 1024
CHUNK = 16 * 1024
DELAY = 0.12


class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self._headers()

    def do_GET(self):
        if self.path not in ("/slow.bin", "/"):
            self.send_response(404)
            self.end_headers()
            return
        self._headers()
        sent = 0
        block = b"A" * CHUNK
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
        self.send_header("Content-Disposition", "attachment; filename=linys-slow-download.bin")
        self.send_header("Content-Length", str(TOTAL))
        self.end_headers()

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Linys slow download server listening on {HOST}:{PORT}", flush=True)
    server.serve_forever()
