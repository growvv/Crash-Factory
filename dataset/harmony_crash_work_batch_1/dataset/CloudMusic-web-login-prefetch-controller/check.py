#!/usr/bin/env python3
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
MOCK_PORT = 18084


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
        return


def mock_is_ready():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{MOCK_PORT}/inner/version", timeout=2) as resp:
            body = resp.read().decode("utf-8", errors="replace")
        return "codex-cloudmusic-mock" in body
    except Exception:
        return False


def start_mock():
    if mock_is_ready():
        return None
    try:
        server = ThreadingHTTPServer(("0.0.0.0", MOCK_PORT), Handler)
    except OSError as exc:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(1)
            busy = sock.connect_ex(("127.0.0.1", MOCK_PORT)) == 0
        reason = f"Port {MOCK_PORT} is busy" if busy else f"Could not bind port {MOCK_PORT}"
        raise RuntimeError(reason + " but it is not the CloudMusic API mock") from exc
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    deadline = time.time() + 5
    while time.time() < deadline:
        if mock_is_ready():
            return server
        time.sleep(0.2)
    raise RuntimeError("CloudMusic API mock did not become ready")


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


def has_target_signature(text):
    return all(sig in text for sig in META["signatures"])


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    server = start_mock()
    try:
        install(serial)
        before = set(matching_fault_names(serial))
        script_out = run([sys.executable, str(ROOT / "script.py"), serial, "1"], timeout=180, check=False)
        (ROOT / "last_script_output.txt").write_text(script_out, encoding="utf-8", errors="replace")
        time.sleep(1.0)
        new_names = [name for name in matching_fault_names(serial) if name not in before]
        if not new_names:
            print("NOT_REPRODUCED")
            print("No new matching CloudMusic faultlogger entry was created")
            sys.exit(1)
        text = ""
        fault_name = ""
        for name in new_names:
            candidate = read_fault(serial, name)
            if has_target_signature(candidate):
                text = candidate
                fault_name = name
                break
        if not text:
            newest = new_names[0]
            text = read_fault(serial, newest)
            (ROOT / "last_faultlogger.txt").write_text(text, encoding="utf-8", errors="replace")
            print("NOT_REPRODUCED")
            print("New CloudMusic faultlogger entries existed, but none matched all signatures:", new_names)
            sys.exit(1)
        (ROOT / "last_faultlogger.txt").write_text(text, encoding="utf-8", errors="replace")
        print("REPRODUCED")
        print("Faultlogger:", fault_name)
    finally:
        if server is not None:
            server.shutdown()


if __name__ == "__main__":
    main()
