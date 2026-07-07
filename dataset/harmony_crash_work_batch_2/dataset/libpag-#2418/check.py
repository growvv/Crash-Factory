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


def faultlogger_listing(serial):
    return hdc(serial, "shell", "ls -lt /data/log/faultlog/faultlogger 2>/dev/null", timeout=30, check=False)


def matching_fault_names(serial):
    names = []
    for line in faultlogger_listing(serial).splitlines():
        if f"cppcrash-{PKG}" in line:
            names.append(line.split()[-1])
    return names


def read_fault(serial, name):
    return hdc(serial, "shell", f"cat /data/log/faultlog/faultlogger/{name}", timeout=60, check=False)


def install(serial):
    hap = ROOT / META["buggy_hap"]
    if not hap.exists():
        raise FileNotFoundError(hap)
    hdc(serial, "shell", f"aa force-stop {PKG}", check=False)
    hdc(serial, "uninstall", PKG, timeout=60, check=False)
    out = hdc(serial, "install", "-r", str(hap), timeout=180, check=False)
    if "successfully" not in out.lower() and "success" not in out.lower():
        raise RuntimeError(out)


def main():
    serial = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:5555"
    install(serial)
    before = set(matching_fault_names(serial))
    script_out = run([sys.executable, str(ROOT / "script.py"), serial, "1"], timeout=180, check=False)
    (ROOT / "last_script_output.txt").write_text(script_out, encoding="utf-8", errors="replace")
    time.sleep(1.0)
    new_names = [name for name in matching_fault_names(serial) if name not in before]
    if not new_names:
        print("NOT_REPRODUCED")
        print("No new matching faultlogger entry was created")
        sys.exit(1)
    name = new_names[0]
    text = read_fault(serial, name)
    (ROOT / "last_faultlogger.txt").write_text(text, encoding="utf-8", errors="replace")
    missing = [sig for sig in META["signatures"] if sig not in text]
    if missing:
        print("NOT_REPRODUCED")
        print("Missing signatures:", missing)
        print("Newest fault:", name)
        sys.exit(1)
    print("REPRODUCED")
    print("Faultlogger:", name)


if __name__ == "__main__":
    main()
