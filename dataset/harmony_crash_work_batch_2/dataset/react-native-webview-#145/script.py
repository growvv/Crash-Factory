#!/usr/bin/env python3
import subprocess
import sys
import time


DEFAULT_PKG = "com.example.webview145buggy"
ABILITY = "EntryAbility"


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


def trigger(serial, pkg=DEFAULT_PKG, cycles=1):
    for _ in range(cycles):
        hdc(serial, "shell", f"aa force-stop {pkg}", check=False)
        hdc(serial, "shell", f"aa start -b {pkg} -a {ABILITY}", timeout=30)
        time.sleep(1.2)
        hdc(serial, "shell", "uitest uiInput keyEvent Home", timeout=30, check=False)
        time.sleep(0.4)


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    pkg = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_PKG
    cycles = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    trigger(serial, pkg, cycles)


if __name__ == "__main__":
    main()
