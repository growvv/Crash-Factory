#!/usr/bin/env python3
import json
import re
import subprocess
import sys
import time


PKG = "com.example.myapplication"
ABILITY = "EntryAbility"
REMOTE_LAYOUT = "/data/local/tmp/easyslimming_dataset_layout.json"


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


def dump_layout(serial):
    hdc(serial, "shell", f"uitest dumpLayout -p {REMOTE_LAYOUT}", timeout=30, check=False)
    return hdc(serial, "shell", f"cat {REMOTE_LAYOUT}", timeout=30, check=False)


def parse_bounds(bounds):
    match = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds or "")
    if not match:
        return None
    left, top, right, bottom = map(int, match.groups())
    return (left, top, right, bottom)


def walk_nodes(node):
    yield node
    for child in node.get("children", []) if isinstance(node, dict) else []:
        yield from walk_nodes(child)


def find_text_node(layout_text, text):
    try:
        root = json.loads(layout_text)
    except json.JSONDecodeError:
        return None
    for node in walk_nodes(root):
        attrs = node.get("attributes", {})
        if attrs.get("text") == text or attrs.get("originalText") == text:
            bounds = parse_bounds(attrs.get("bounds"))
            if bounds:
                return bounds
    return None


def click_text(serial, layout_text, text, fallback=None):
    bounds = find_text_node(layout_text, text)
    if bounds:
        left, top, right, bottom = bounds
        click(serial, (left + right) // 2, (top + bottom) // 2)
        return True
    if fallback:
        click(serial, fallback[0], fallback[1])
        return True
    return False


def start_app(serial):
    hdc(serial, "shell", f"aa force-stop {PKG}", timeout=30, check=False)
    time.sleep(0.5)
    hdc(serial, "shell", f"aa start -a {ABILITY} -b {PKG}", timeout=40)


def trigger_once(serial, cycle):
    start_app(serial)
    last_layout = ""
    home_rendered = False
    deadline = time.time() + 8.0
    while time.time() < deadline:
        time.sleep(1.0)
        last_layout = dump_layout(serial)
        if "轻松减重" in last_layout and "设置目标体重" in last_layout:
            home_rendered = True
            break

    if home_rendered:
        print(f"CYCLE {cycle}: HOME_RENDERED")
        clicked = click_text(serial, last_layout, "设置目标体重", fallback=(658, 2374))
        print(f"CYCLE {cycle}: TARGET_BUTTON_CLICKED={clicked}")
        time.sleep(1.0)
        dialog_layout = dump_layout(serial)
        print(f"CYCLE {cycle}: DIALOG_LAYOUT_HAS_TITLE={'设置目标体重' in dialog_layout}")
        cancel_layout = dialog_layout
        if click_text(serial, cancel_layout, "取消"):
            print(f"CYCLE {cycle}: CANCEL_CLICKED=True")
    else:
        print(f"CYCLE {cycle}: NO_HOME_RENDERED")
        # In the buggy build the crash is raised while the Index page constructs
        # TargetWeightSettingDialog, before the target button can be clicked.
        dump_layout(serial)


def trigger(serial, cycles=1):
    for cycle in range(1, cycles + 1):
        trigger_once(serial, cycle)


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    cycles = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    trigger(serial, cycles)


if __name__ == "__main__":
    main()

