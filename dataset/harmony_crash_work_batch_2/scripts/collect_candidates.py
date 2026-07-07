import json
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "logs"
LOGS.mkdir(parents=True, exist_ok=True)

REPOS = [
    "SolidFaker/ohtotptoken",
    "iamhyc/Aigis",
    "awaLiny2333/LinysBrowser_NEXT",
    "xiaobaigroup/ClashBox",
    "LongLiveY96/chatcube",
    "yabi-zzh/simple-live-ohos",
    "Chenlvin/Melotopia-HMOS",
    "Chenlvin/CloudMusic-HarmonyOSNext",
    "DaLongZhuaZi/manxia",
    "Gokr-ble/LocalSendLite_HarmonyOS_NEXT",
    "azhuge233/Wake-HarmonyOS",
    "Edge-Music/Community",
    "Gramony/Gramony",
    "awaLiny2333/STUFFS_NEXT",
    "ForestBook/TelegramHarmony",
    "SolidFaker/V2rayOH",
    "OSpark-Team/NextPaste",
    "DeadlinerStudio/DeadlinerNEXT",
    "Shyky/163music",
    "RohyTeam/Player",
    "0-a-e/Oithona",
    "Gokr-ble/LocalSendLite_HarmonyOS_NEXT",
    "jiegec/NetworkToolsHarmony",
]

REPOS = [repo for repo in REPOS if "/" in repo]

CRASH_RE = re.compile(
    r"闪退|崩溃|crash|fatal|jscrash|cppcrash|TypeError|Cannot read|NullPointer|SIGSEGV|卡死|退出|打不开|报错|异常",
    re.I,
)
FIX_RE = re.compile(r"已修复|修复|fixed|fix(ed)?|下个版本|next version|resolved|close[sd]?", re.I)
REPRO_RE = re.compile(r"复现|repro|steps|步骤|100%|稳定|必现|触发|操作", re.I)
HAP_RE = re.compile(r"\.(hap|app|hsp|har|zip)$", re.I)


def gh_json(args, timeout=45):
    try:
        proc = subprocess.run(
            ["gh", *args],
            cwd=str(ROOT),
            text=True,
            encoding="utf-8",
            errors="replace",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return None, "timeout"
    if proc.returncode != 0:
        return None, proc.stderr.strip()
    try:
        return json.loads(proc.stdout or "null"), None
    except json.JSONDecodeError as exc:
        return None, f"json decode failed: {exc}: {proc.stdout[:200]}"


def release_assets(repo):
    releases, err = gh_json(
        [
            "release",
            "list",
            "-R",
            repo,
            "--limit",
            "12",
            "--json",
            "tagName,name,publishedAt,isPrerelease",
        ]
    )
    if not releases:
        return []
    result = []
    for rel in releases:
        detail, _ = gh_json(["release", "view", "-R", repo, rel["tagName"], "--json", "assets,url"], timeout=20)
        assets = []
        if detail:
            for asset in detail.get("assets", []):
                assets.append(
                    {
                        "name": asset.get("name"),
                        "size": asset.get("size"),
                        "url": asset.get("url"),
                        "downloadUrl": asset.get("apiUrl") or asset.get("url"),
                        "isHarmonyAsset": bool(HAP_RE.search(asset.get("name") or "")),
                    }
                )
        result.append({**rel, "assets": assets, "hasHarmonyAsset": any(a["isHarmonyAsset"] for a in assets)})
    return result


def closed_issues(repo):
    issues, err = gh_json(
        [
            "issue",
            "list",
            "-R",
            repo,
            "--state",
            "closed",
            "--limit",
            "120",
            "--json",
            "number,title,body,comments,closedAt,createdAt,url,labels",
        ]
    )
    return issues or []


def score_issue(issue, repo_has_hap):
    text = f"{issue.get('title') or ''}\n{issue.get('body') or ''}\n"
    for c in issue.get("comments") or []:
        text += f"\n{c.get('body') or ''}"
    score = 0
    if CRASH_RE.search(text):
        score += 4
    if FIX_RE.search(text):
        score += 3
    if REPRO_RE.search(text):
        score += 2
    if "```" in text or "Stacktrace" in text or "Reason:" in text:
        score += 2
    if repo_has_hap:
        score += 2
    if len(text) > 300:
        score += 1
    return score, text


def main():
    report = []
    for repo in sorted(set(REPOS)):
        releases = release_assets(repo)
        repo_has_hap = any(rel["hasHarmonyAsset"] for rel in releases)
        issues = []
        for issue in closed_issues(repo):
            score, text = score_issue(issue, repo_has_hap)
            if score >= 6:
                issues.append(
                    {
                        "repo": repo,
                        "number": issue.get("number"),
                        "title": issue.get("title"),
                        "url": issue.get("url"),
                        "createdAt": issue.get("createdAt"),
                        "closedAt": issue.get("closedAt"),
                        "score": score,
                        "hasCrashKeyword": bool(CRASH_RE.search(text)),
                        "hasFixKeyword": bool(FIX_RE.search(text)),
                        "hasReproKeyword": bool(REPRO_RE.search(text)),
                        "bodyPreview": re.sub(r"\s+", " ", issue.get("body") or "")[:500],
                    }
                )
        issues.sort(key=lambda item: (-item["score"], item["number"] or 0))
        report.append(
            {
                "repo": repo,
                "hasHarmonyReleaseAsset": repo_has_hap,
                "harmonyReleases": [
                    {
                        "tagName": rel["tagName"],
                        "name": rel["name"],
                        "publishedAt": rel["publishedAt"],
                        "assets": [a["name"] for a in rel["assets"] if a["isHarmonyAsset"]],
                    }
                    for rel in releases
                    if rel["hasHarmonyAsset"]
                ],
                "candidateIssues": issues,
            }
        )

    out_json = LOGS / "candidate_scan_report.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = ["# Harmony Crash Candidate Scan", ""]
    for repo in report:
        if not repo["hasHarmonyReleaseAsset"] and not repo["candidateIssues"]:
            continue
        lines.append(f"## {repo['repo']}")
        lines.append(f"- HAP/App release assets: {'yes' if repo['hasHarmonyReleaseAsset'] else 'no'}")
        for rel in repo["harmonyReleases"][:8]:
            assets = ", ".join(rel["assets"])
            lines.append(f"  - `{rel['tagName']}` ({rel['publishedAt']}): {assets}")
        if repo["candidateIssues"]:
            lines.append("- Candidate issues:")
            for issue in repo["candidateIssues"][:12]:
                flags = []
                if issue["hasCrashKeyword"]:
                    flags.append("crash")
                if issue["hasFixKeyword"]:
                    flags.append("fix")
                if issue["hasReproKeyword"]:
                    flags.append("repro")
                lines.append(
                    f"  - score {issue['score']} [{', '.join(flags)}] "
                    f"#{issue['number']} {issue['title']} - {issue['url']}"
                )
        lines.append("")

    out_md = LOGS / "candidate_scan_report.md"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(out_json)
    print(out_md)


if __name__ == "__main__":
    main()
