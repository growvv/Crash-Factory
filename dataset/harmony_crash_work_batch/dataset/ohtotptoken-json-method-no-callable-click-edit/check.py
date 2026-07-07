#!/usr/bin/env python3
import json
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
META = json.loads((ROOT / "metadata.json").read_text(encoding="utf-8"))
PKG = META["package"]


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


def matching_fault_names(serial):
    listing = hdc(serial, "shell", "ls -lt /data/log/faultlog/faultlogger 2>/dev/null", timeout=30, check=False)
    names = []
    for line in listing.splitlines():
        if f"jscrash-{PKG}" in line:
            names.append(line.split()[-1])
    return names


def read_fault(serial, name):
    return hdc(serial, "shell", f"cat /data/log/faultlog/faultlogger/{name}", timeout=60, check=False)


def has_target_signature(text):
    return all(sig in text for sig in META["signatures"])


def install_hap(serial, key):
    hap = ROOT / META[key]
    if not hap.exists():
        raise FileNotFoundError(hap)
    hdc(serial, "shell", f"aa force-stop {PKG}", timeout=30, check=False)
    hdc(serial, "shell", f"bm uninstall -n {PKG}", timeout=60, check=False)
    hdc(serial, "uninstall", PKG, timeout=60, check=False)
    out = hdc(serial, "install", "-r", str(hap), timeout=180, check=False)
    if "successfully" not in out.lower() and "success" not in out.lower():
        raise RuntimeError(out)


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    cycles = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    install_hap(serial, "buggy_hap")
    before = set(matching_fault_names(serial))
    script_out = run([sys.executable, str(ROOT / "script.py"), serial, str(cycles)], timeout=320, check=False)
    (ROOT / "last_script_output.txt").write_text(script_out, encoding="utf-8", errors="replace")
    time.sleep(1.0)
    new_names = [name for name in matching_fault_names(serial) if name not in before]
    if not new_names:
        print("NOT_REPRODUCED")
        print("No new ohtotptoken faultlogger entry was created")
        sys.exit(1)
    matched = []
    for name in new_names:
        text = read_fault(serial, name)
        if has_target_signature(text):
            matched.append(name)
            (ROOT / "last_faultlogger.txt").write_text(text, encoding="utf-8", errors="replace")
    if len(matched) >= cycles:
        print(f"REPRODUCED_{cycles}_OF_{cycles}")
        print("Faultloggers:", ", ".join(matched[:cycles]))
        return
    if matched:
        print("NOT_STABLE")
        print(f"Matched {len(matched)} of {cycles} required target faultlogger entries:", matched)
        sys.exit(1)
    for name in new_names:
        text = read_fault(serial, name)
        if has_target_signature(text):
            return
    newest = new_names[0]
    (ROOT / "last_faultlogger.txt").write_text(read_fault(serial, newest), encoding="utf-8", errors="replace")
    print("NOT_REPRODUCED")
    print("New ohtotptoken faultlogger entries existed, but none matched all signatures:", new_names)
    sys.exit(1)


if __name__ == "__main__":
    main()
