#!/usr/bin/env python3
import base64
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PKG = "com.rnoh.svg"
ABILITY = "EntryAbility"
PORT = 18080
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAAWElEQVR4nO3PQQ3AIADAQED9d25G"
    "BlkQbF6S9M7sZQd4bQBPwK8AnqAB6AkagJ6gAegJGoCeoAHoCRqAnqAB6AkagJ6gAegJ"
    "GoCeoAHoCRqAnqAB6AkagJ4A3RcBQAH30aN4AAAAAElFTkSuQmCC"
)


def run(cmd, timeout=60, check=True):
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


def hdc(serial, *args, timeout=60, check=True):
    return run(["hdc", "-t", serial, *args], timeout=timeout, check=check)


class SlowPngHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep(1.2)
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(PNG)))
        self.end_headers()
        self.wfile.write(PNG)

    def log_message(self, fmt, *args):
        pass


def port_is_open(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.25)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def start_server():
    if port_is_open(PORT):
        return None
    server = ThreadingHTTPServer(("0.0.0.0", PORT), SlowPngHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    deadline = time.time() + 3
    while time.time() < deadline:
        if port_is_open(PORT):
            return server
        time.sleep(0.05)
    raise RuntimeError("delayed image server did not start")


def trigger(serial, cycles=6):
    server = start_server()
    try:
        hdc(serial, "shell", f"aa force-stop {PKG}", check=False)
        hdc(serial, "shell", f"aa start -b {PKG} -a {ABILITY}", timeout=30)
        time.sleep(max(8.0, cycles * 3.0))
        hdc(serial, "shell", "uitest uiInput keyEvent Home", timeout=30, check=False)
        time.sleep(1.0)
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    cycles = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    trigger(serial, cycles)


if __name__ == "__main__":
    main()
