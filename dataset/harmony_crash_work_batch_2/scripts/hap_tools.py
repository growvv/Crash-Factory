#!/usr/bin/env python3
import argparse
import glob
import json
import subprocess
import sys
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APKS = ROOT / "apks"
LOGS = ROOT / "logs"


def run(cmd, timeout=120, cwd=ROOT, check=True):
    res = subprocess.run(
        cmd,
        cwd=str(cwd),
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
    )
    if check and res.returncode != 0:
        raise RuntimeError("{}\n{}".format(" ".join(map(str, cmd)), res.stdout))
    return res.stdout


def read_pack_info(path: Path):
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        pack_name = next((name for name in names if name.endswith("pack.info")), None)
        if not pack_name:
            raise RuntimeError(f"No pack.info found in {path}")
        data = zf.read(pack_name).decode("utf-8", errors="replace")
    return json.loads(data)


def api_from_sdk_version(value):
    if value is None:
        return None
    if isinstance(value, int):
        raw = value
    else:
        text = str(value).strip()
        if text.isdigit():
            raw = int(text)
        else:
            return None
    if raw < 1000:
        return raw
    return raw % 1000


def summarize_pack(path: Path):
    pack = read_pack_info(path)
    summary_pack = pack.get("summary") or {}
    app = pack.get("app") or summary_pack.get("app") or {}
    version = app.get("version") or {}
    summary = {
        "path": str(path),
        "name": path.name,
        "modules": [],
        "bundleName": None,
        "versionName": None,
        "versionCode": None,
        "compatibleSdkVersion": None,
        "targetSdkVersion": None,
        "compatibleApi": None,
        "targetApi": None,
        "abilities": [],
    }
    summary["bundleName"] = pack.get("bundleName") or app.get("bundleName")
    summary["versionName"] = pack.get("versionName") or app.get("versionName") or version.get("name")
    summary["versionCode"] = pack.get("versionCode") or app.get("versionCode") or version.get("code")
    summary["compatibleSdkVersion"] = (
        pack.get("compatibleSdkVersion")
        or app.get("compatibleSdkVersion")
        or summary_pack.get("compatibleSdkVersion")
    )
    summary["targetSdkVersion"] = (
        pack.get("targetSdkVersion")
        or app.get("targetSdkVersion")
        or summary_pack.get("targetSdkVersion")
    )
    modules = pack.get("modules") or pack.get("moduleInfos") or summary_pack.get("modules") or []
    for module in modules:
        api_version = module.get("apiVersion") or {}
        module_info = {
            "name": module.get("name") or module.get("moduleName") or module.get("distro", {}).get("moduleName"),
            "type": module.get("type") or module.get("moduleType"),
            "mainAbility": module.get("mainAbility"),
            "abilities": [],
        }
        for ability in module.get("abilities") or module.get("abilityInfos") or []:
            ability_name = ability.get("name") or ability.get("abilityName")
            if ability_name:
                module_info["abilities"].append(ability_name)
                summary["abilities"].append(ability_name)
        if module_info["mainAbility"] and module_info["mainAbility"] not in summary["abilities"]:
            summary["abilities"].append(module_info["mainAbility"])
        summary["modules"].append(module_info)
        for key in ("bundleName", "versionName", "versionCode", "compatibleSdkVersion", "targetSdkVersion"):
            if summary.get(key) is None and module.get(key) is not None:
                summary[key] = module.get(key)
        if summary["compatibleSdkVersion"] is None and api_version.get("compatible") is not None:
            summary["compatibleSdkVersion"] = api_version.get("compatible")
        if summary["targetSdkVersion"] is None and api_version.get("target") is not None:
            summary["targetSdkVersion"] = api_version.get("target")
    summary["compatibleApi"] = api_from_sdk_version(summary["compatibleSdkVersion"])
    summary["targetApi"] = api_from_sdk_version(summary["targetSdkVersion"])
    return summary


def gh_json(args, timeout=45):
    out = run(["gh", *args], timeout=timeout)
    return json.loads(out or "null")


def download_release(repo, tag, asset_pattern, output_name=None):
    APKS.mkdir(parents=True, exist_ok=True)
    args = ["release", "download", tag, "-R", repo, "-p", asset_pattern, "-D", str(APKS), "--clobber"]
    before = {p.name for p in APKS.iterdir() if p.is_file()}
    run(["gh", *args], timeout=240)
    after = [p for p in APKS.iterdir() if p.is_file() and p.name not in before]
    if not after:
        matches = sorted(APKS.glob(asset_pattern))
        after = matches
    if not after:
        raise RuntimeError(f"No downloaded asset matched {repo} {tag} {asset_pattern}")
    path = max(after, key=lambda p: p.stat().st_mtime)
    if output_name and path.name != output_name:
        dest = APKS / output_name
        if dest.exists():
            dest.unlink()
        path.rename(dest)
        path = dest
    return path


def list_releases(repo, limit):
    releases = gh_json(["release", "list", "-R", repo, "--limit", str(limit), "--json", "tagName,name,publishedAt"])
    output = []
    for rel in releases:
        detail = gh_json(["release", "view", "-R", repo, rel["tagName"], "--json", "assets,url"], timeout=30)
        assets = []
        for asset in detail.get("assets", []):
            name = asset.get("name") or ""
            if name.lower().endswith((".hap", ".app", ".zip")):
                assets.append({"name": name, "size": asset.get("size"), "url": asset.get("url")})
        if assets:
            output.append({**rel, "assets": assets})
    return output


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    info = sub.add_parser("info")
    info.add_argument("paths", nargs="+")
    dl = sub.add_parser("download")
    dl.add_argument("repo")
    dl.add_argument("tag")
    dl.add_argument("asset_pattern")
    dl.add_argument("--output")
    ls = sub.add_parser("releases")
    ls.add_argument("repo")
    ls.add_argument("--limit", type=int, default=12)
    args = parser.parse_args()

    if args.cmd == "info":
        rows = []
        for item in args.paths:
            matches = glob.glob(item)
            if not matches:
                matches = [item]
            for match in matches:
                rows.append(summarize_pack(Path(match)))
        print(json.dumps(rows if len(rows) > 1 else rows[0], ensure_ascii=False, indent=2))
    elif args.cmd == "download":
        path = download_release(args.repo, args.tag, args.asset_pattern, args.output)
        print(json.dumps(summarize_pack(path), ensure_ascii=False, indent=2))
    elif args.cmd == "releases":
        print(json.dumps(list_releases(args.repo, args.limit), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
