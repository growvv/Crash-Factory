#!/usr/bin/env python3
import subprocess
import sys
import time


PKG = "lri.enbin.totptoken"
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
    time.sleep(4.0)

    # The seeded token is visible on the Token tab. Tap the tab first so repeated
    # cycles do not inherit the previous page selection.
    uitest(serial, "uiInput click 329 238", timeout=30, check=False)
    time.sleep(0.8)
    uitest(serial, "dumpLayout -p /data/local/tmp/ohtotp_json_method_home_layout.json", timeout=30, check=False)

    # Reveal the existing swipe actions on the token row, then tap the edit action.
    uitest(serial, "uiInput swipe 1100 490 180 490 600", timeout=30)
    time.sleep(1.0)
    uitest(serial, "dumpLayout -p /data/local/tmp/ohtotp_json_method_after_swipe_layout.json", timeout=30, check=False)
    uitest(serial, "uiInput click 1194 491", timeout=30)
    time.sleep(3.0)
    uitest(serial, "dumpLayout -p /data/local/tmp/ohtotp_json_method_after_edit_layout.json", timeout=30, check=False)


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
