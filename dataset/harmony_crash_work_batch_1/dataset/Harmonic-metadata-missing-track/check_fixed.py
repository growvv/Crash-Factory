#!/usr/bin/env python3
import json
import subprocess
import sys
import time
from pathlib import Path

import check


ROOT = Path(__file__).resolve().parent
META = json.loads((ROOT / "metadata.json").read_text(encoding="utf-8"))
PKG = META["package"]


def run(cmd, timeout=120, check_result=True):
    res = subprocess.run(
        cmd,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
    )
    if check_result and res.returncode != 0:
        raise RuntimeError("{}\n{}".format(" ".join(cmd), res.stdout))
    return res.stdout


def hdc(serial, *args, timeout=120, check_result=True):
    return run(["hdc", "-t", serial, *args], timeout=timeout, check_result=check_result)


def matching_fault_names(serial):
    return check.matching_fault_names(serial)


def read_fault(serial, name):
    return check.read_fault(serial, name)


def install(serial):
    hap = ROOT / META["fixed_hap"]
    if not hap.exists():
        raise FileNotFoundError(hap)
    hdc(serial, "shell", f"aa force-stop {PKG}", check_result=False)
    hdc(serial, "uninstall", PKG, timeout=60, check_result=False)
    out = hdc(serial, "install", "-r", str(hap), timeout=180, check_result=False)
    if "successfully" not in out.lower() and "success" not in out.lower():
        raise RuntimeError(out)


def has_target_signature(text):
    return all(sig in text for sig in META["signatures"])


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    cycles = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    server = check.start_mock()
    try:
        install(serial)
        before = set(matching_fault_names(serial))
        script_out = run([sys.executable, str(ROOT / "script.py"), serial, str(cycles)], timeout=260, check_result=False)
        (ROOT / "fixed_negative_script_output.txt").write_text(script_out, encoding="utf-8", errors="replace")
        time.sleep(1.0)
        after = matching_fault_names(serial)
        new_names = [name for name in after if name not in before]
        (ROOT / "fixed_negative_faultlogger_listing.txt").write_text("\n".join(after), encoding="utf-8")
        for name in new_names:
            text = read_fault(serial, name)
            if has_target_signature(text):
                (ROOT / "fixed_negative_faultlogger.txt").write_text(text, encoding="utf-8", errors="replace")
                print("FIXED_NEGATIVE_FAILED")
                print("Unexpected matching faultlogger:", name)
                sys.exit(1)
        print("FIXED_NEGATIVE_PASSED")
        print(f"No new matching Harmonic faultlogger entry after {cycles} trigger cycles")
    finally:
        if server is not None:
            server.shutdown()


if __name__ == "__main__":
    main()
