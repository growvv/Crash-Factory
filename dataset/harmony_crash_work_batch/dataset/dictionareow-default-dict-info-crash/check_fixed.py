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


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    cycles = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    check.install_hap(serial, "fixed_hap")
    before = set(check.matching_fault_names(serial))
    script_out = run([sys.executable, str(ROOT / "script.py"), serial, str(cycles)], timeout=320, check_result=False)
    (ROOT / "fixed_negative_script_output.txt").write_text(script_out, encoding="utf-8", errors="replace")
    time.sleep(1.0)
    after = check.matching_fault_names(serial)
    new_names = [name for name in after if name not in before]
    (ROOT / "fixed_negative_faultlogger_listing.txt").write_text("\n".join(after), encoding="utf-8")
    for name in new_names:
        text = check.read_fault(serial, name)
        if check.has_target_signature(text):
            (ROOT / "fixed_negative_faultlogger.txt").write_text(text, encoding="utf-8", errors="replace")
            print("FIXED_NEGATIVE_FAILED")
            print("Unexpected matching Dictionareow faultlogger:", name)
            sys.exit(1)
    print("FIXED_NEGATIVE_PASSED")
    print(f"No new matching Dictionareow faultlogger entry after {cycles} trigger cycles")


if __name__ == "__main__":
    main()
