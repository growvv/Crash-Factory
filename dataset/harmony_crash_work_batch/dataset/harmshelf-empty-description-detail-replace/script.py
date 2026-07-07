#!/usr/bin/env python3
import subprocess
import sys
import time


PKG = "com.shanyan.harmshelf"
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


def uitest(serial, command, timeout=30, check=True):
    return hdc(serial, "shell", "uitest " + command, timeout=timeout, check=check)


def trigger_once(serial):
    hdc(serial, "shell", f"aa force-stop {PKG}", timeout=30, check=False)
    uitest(serial, "uiInput keyEvent HOME", timeout=30, check=False)
    time.sleep(0.5)
    hdc(serial, "shell", f"aa start -b {PKG} -a {ABILITY}", timeout=40)
    time.sleep(5.0)

    # The deterministic login seed opens the mock Audiobookshelf home. The
    # single book card then loads a detail payload whose description is null.
    uitest(serial, "dumpLayout -p /data/local/tmp/harmshelf_empty_home_layout.json", timeout=30, check=False)
    uitest(serial, "uiInput click 353 906", timeout=30)
    time.sleep(3.0)
    uitest(serial, "dumpLayout -p /data/local/tmp/harmshelf_empty_detail_layout.json", timeout=30, check=False)


def trigger(serial, cycles=3):
    for index in range(cycles):
        trigger_once(serial)
        if index + 1 < cycles:
            time.sleep(1.0)


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    cycles = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    trigger(serial, cycles)


if __name__ == "__main__":
    main()
