#!/usr/bin/env python3
import re
import subprocess
import sys
import time
from pathlib import Path


PKG = "cc.chenlvin.cloudmusic"
ABILITY = "EntryAbility"
API_URL = "http://10.0.2.2:18084"
ROOT = Path(__file__).resolve().parent
REMOTE_SETTINGS = f"/data/app/el2/100/base/{PKG}/haps/entry/preferences/Settings"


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


def click(serial, x, y, delay=0.8):
    hdc(serial, "shell", f"uitest uiInput click {x} {y}", timeout=30)
    time.sleep(delay)


def key(serial, name, delay=0.8):
    hdc(serial, "shell", f"uitest uiInput keyEvent {name}", timeout=30)
    time.sleep(delay)


def layout(serial):
    remote = "/data/local/tmp/cloudmusic_dataset_layout.json"
    hdc(serial, "shell", f"uitest dumpLayout -p {remote}", timeout=30, check=False)
    return hdc(serial, "shell", f"cat {remote}", timeout=30, check=False)


def maybe_allow_notifications(serial):
    text = layout(serial)
    if "com.ohos.notificationdialog" in text or "notificationDialog" in text:
        click(serial, 946, 1657, 1.2)


def close_sheet_if_present(serial):
    for _ in range(3):
        text = layout(serial)
        if "SheetWrapper" not in text and "SheetPage" not in text:
            return
        click(serial, 126, 297, 1.0)


def start_app(serial):
    hdc(serial, "shell", f"aa start -b {PKG} -a {ABILITY}", timeout=40)
    time.sleep(4.0)
    maybe_allow_notifications(serial)
    close_sheet_if_present(serial)
    time.sleep(1.0)


def seed_api_preferences(serial):
    local = ROOT / "cloudmusic_Settings_seed.runtime.xml"
    hdc(serial, "shell", f"aa force-stop {PKG}", timeout=30, check=False)
    start_app(serial)
    hdc(serial, "shell", f"aa force-stop {PKG}", timeout=30, check=False)
    out = hdc(serial, "file", "recv", REMOTE_SETTINGS, str(local), timeout=60, check=False)
    if not local.exists() or local.stat().st_size == 0:
        raise RuntimeError("Could not pull CloudMusic settings preference\n" + out)
    text = local.read_text(encoding="utf-8", errors="replace")
    escaped_url = API_URL.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if 'key="apiUrl"' in text:
        text = re.sub(r'<string key="apiUrl">.*?</string>', f'<string key="apiUrl">{escaped_url}</string>', text)
    else:
        text = text.replace('>', f'><string key="apiUrl">{escaped_url}</string>', 1)
    local.write_text(text, encoding="utf-8")
    out = hdc(serial, "file", "send", str(local), REMOTE_SETTINGS, timeout=60, check=False)
    if "FileTransfer finish" not in out:
        raise RuntimeError("Could not push CloudMusic settings preference\n" + out)


def trigger_once(serial):
    hdc(serial, "shell", f"aa force-stop {PKG}", timeout=30, check=False)
    start_app(serial)
    time.sleep(2.5)
    click(serial, 1097, 2637, 1.0)
    time.sleep(1.5)
    click(serial, 658, 1204, 1.8)
    click(serial, 426, 782, 5.0)


def trigger(serial, cycles=1):
    seed_api_preferences(serial)
    for _ in range(cycles):
        trigger_once(serial)


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    cycles = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    trigger(serial, cycles)


if __name__ == "__main__":
    main()
