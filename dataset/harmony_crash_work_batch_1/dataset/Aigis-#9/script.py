#!/usr/bin/env python3
import subprocess
import sys
import time


PKG = "com.atomicservice.5765880207855519999"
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


def trigger(serial, cycles=1):
    hdc(serial, "shell", f"aa force-stop {PKG}", check=False)
    for _ in range(cycles):
        hdc(serial, "shell", f"aa start -b {PKG} -a {ABILITY}", timeout=30)
        time.sleep(2.5)
        hdc(serial, "shell", "uitest uiInput swipe 1180 444 480 444 1200", timeout=30)
        time.sleep(1.0)
        hdc(serial, "shell", "uitest uiInput click 1190 444", timeout=30)
        time.sleep(2.0)
        hdc(serial, "shell", f"aa force-stop {PKG}", timeout=30, check=False)
        time.sleep(0.6)


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    cycles = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    trigger(serial, cycles)


if __name__ == "__main__":
    main()
