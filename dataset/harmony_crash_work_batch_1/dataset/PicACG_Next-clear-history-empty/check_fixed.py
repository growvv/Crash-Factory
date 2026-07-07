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
    return [line.split()[-1] for line in listing.splitlines() if f"jscrash-{PKG}" in line]


def read_fault(serial, name):
    return hdc(serial, "shell", f"cat /data/log/faultlog/faultlogger/{name}", timeout=60, check=False)


def install(serial):
    hap = ROOT / META["fixed_hap"]
    if not hap.exists():
        raise FileNotFoundError(hap)
    hdc(serial, "shell", f"aa force-stop {PKG}", check=False)
    hdc(serial, "uninstall", PKG, timeout=60, check=False)
    out = hdc(serial, "install", "-r", str(hap), timeout=180, check=False)
    if "successfully" not in out.lower() and "success" not in out.lower():
        raise RuntimeError(out)


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    cycles = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    install(serial)
    before = set(matching_fault_names(serial))
    script_out = run([sys.executable, str(ROOT / "script.py"), serial, str(cycles)], timeout=240, check=False)
    (ROOT / "fixed_negative_script_output.txt").write_text(script_out, encoding="utf-8", errors="replace")
    time.sleep(1.0)
    new_names = [name for name in matching_fault_names(serial) if name not in before]
    bad = []
    for name in new_names:
        text = read_fault(serial, name)
        if all(sig in text for sig in META["signatures"]):
            bad.append(name)
    if bad:
        (ROOT / "fixed_negative_faultlogger_listing.txt").write_text("\n".join(bad), encoding="utf-8")
        print("FIXED_NEGATIVE_FAILED")
        print("Matching fixed-side faultlogger entries:", bad)
        sys.exit(1)
    (ROOT / "fixed_negative_faultlogger_listing.txt").write_text("\n".join(new_names), encoding="utf-8")
    print("FIXED_NEGATIVE_PASSED")
    print("Cycles:", cycles)


if __name__ == "__main__":
    main()
