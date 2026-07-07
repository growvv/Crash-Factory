#!/usr/bin/env python3
"""
Wide Android crash issue search - Miner phase pre-filter.

Ported from the HarmonyOS project's dataset/harmony_crash_work_batch_2/scripts/
wide_issue_search.py. Same scoring shape (search GitHub -> hydrate candidate
issues -> score by crash/fix/app-signal keyword hits -> rank), with:
  - QUERIES retargeted from HarmonyOS/ArkTS/faultlogger terms to Android
    crash/ANR/logcat/tombstone terms.
  - repo_tree_hints() retargeted from HarmonyOS build files (build-profile.json5,
    hvigorfile) to Android build files (build.gradle, AndroidManifest.xml).
  - APP_TERMS retargeted from "harmonyos"/"arkts" to "android"/"logcat"/"anr".

This script is a standalone pre-filter that produces a ranked candidate list
for a human (or the Miner agent) to triage - it does not itself decide which
candidates become tasks. Output: logs/wide_issue_search.json (full data) and
logs/wide_issue_search.md (human-readable ranked summary).
"""
import json
import subprocess
import time
from pathlib import Path
from urllib.parse import quote


ROOT = Path(__file__).resolve().parent
LOGS = ROOT / "logs"
LOGS.mkdir(parents=True, exist_ok=True)


QUERIES = [
    '"FATAL EXCEPTION" crash',
    '"FATAL EXCEPTION" reproduce',
    '"NullPointerException" crash steps to reproduce',
    '"ANR" "Application Not Responding"',
    '"am_anr" reproduce',
    'logcat crash "Caused by"',
    'tombstone SIGSEGV android',
    'tombstone SIGABRT android',
    '"java.lang.NullPointerException" fix',
    '"java.lang.IllegalStateException" crash fix',
    '"IndexOutOfBoundsException" crash android',
    '"ClassCastException" crash android',
    'crash androidx fix reproduce',
    'label:bug crash steps to reproduce android',
    'label:bug ANR android',
    '"Fatal Exception" "at com.android"',
    '"E AndroidRuntime" crash',
    '"Process:" "PID:" crash fix',
    'crash "onCreate" "at com" fix',
    'reproducible crash android fixed in',
]

CRASH_TERMS = [
    "crash",
    "fatal exception",
    "anr",
    "nullpointerexception",
    "illegalstateexception",
    "indexoutofboundsexception",
    "classcastexception",
    "sigsegv",
    "sigabrt",
    "tombstone",
    "androidruntime",
    "not responding",
]

FIX_TERMS = [
    "fix",
    "fixed",
    "closes",
    "resolved",
    "resolves",
    "no longer crashes",
    "verified fix",
]

APP_TERMS = [
    "android",
    "logcat",
    "androidmanifest",
    "gradle",
    "activity",
    "fragment",
    "androidx",
]

WEAK_TERMS = [
    "cannot reproduce",
    "unable to reproduce",
    "flaky",
    "duplicate",
    "wontfix",
    "not a bug",
]


def run(cmd, timeout=90, check=True):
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
        raise RuntimeError("{}\n{}".format(" ".join(map(str, cmd)), res.stdout))
    return res.stdout


def gh_api(path, timeout=90, default=None):
    try:
        out = run(["gh", "api", path], timeout=timeout)
        return json.loads(out or "null"), None
    except Exception as exc:
        if default is not None:
            return default, str(exc)
        raise


def gh_json(args, timeout=90, default=None):
    try:
        out = run(["gh", *args], timeout=timeout)
        return json.loads(out or "null"), None
    except Exception as exc:
        if default is not None:
            return default, str(exc)
        raise


def save(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def score_issue(issue):
    text = "\n".join(
        [
            issue.get("title") or "",
            issue.get("body") or "",
            "\n".join((comment.get("body") or "") for comment in issue.get("comments", [])),
        ]
    )
    low = text.lower()
    score = 0
    hits = []
    for term in CRASH_TERMS:
        if term in low:
            score += 3
            hits.append(term)
    for term in FIX_TERMS:
        if term in low:
            score += 1
            hits.append(term)
    for term in APP_TERMS:
        if term.lower() in low:
            score += 1
            hits.append(term)
    for term in WEAK_TERMS:
        if term in low:
            score -= 2
    if "fatal exception" in low and "at com." in low:
        score += 5
    if "steps to reproduce" in low or "reproduce steps" in low:
        score += 3
    if "reason:" in low or "caused by" in low:
        score += 2
    return score, sorted(set(hits))


def repo_release_assets(repo):
    """Look for release-attached APKs (rare but useful when present)."""
    releases, err = gh_json(
        ["release", "list", "-R", repo, "--limit", "20", "--json", "tagName,name,publishedAt"],
        timeout=60,
        default=[],
    )
    if err:
        return [], err
    rows = []
    for rel in releases or []:
        detail, detail_err = gh_json(
            ["release", "view", "-R", repo, rel["tagName"], "--json", "assets,url"],
            timeout=60,
            default={},
        )
        if detail_err:
            continue
        assets = []
        for asset in (detail or {}).get("assets", []):
            name = asset.get("name") or ""
            if name.lower().endswith((".apk", ".aab")):
                assets.append({"name": name, "size": asset.get("size"), "url": asset.get("url")})
        if assets:
            rows.append({**rel, "url": (detail or {}).get("url"), "assets": assets})
    return rows, None


def repo_tree_hints(repo):
    """Confirm this is a real, buildable Android project (not just a snippet repo)."""
    data, err = gh_api(f"/repos/{repo}/contents", timeout=45, default=[])
    if err:
        return {"error": err}
    names = [row.get("name") for row in data or []]
    hints = {
        "has_gradle_build": "build.gradle" in names or "build.gradle.kts" in names,
        "has_settings_gradle": "settings.gradle" in names or "settings.gradle.kts" in names,
        "has_gradlew": "gradlew" in names,
        "has_app_module": "app" in names,
        "top_level": names,
    }
    return hints


def fetch_issue(repo, number):
    issue, err = gh_json(
        [
            "issue",
            "view",
            str(number),
            "-R",
            repo,
            "--json",
            "number,title,body,comments,labels,closedAt,url,author",
        ],
        timeout=90,
        default=None,
    )
    if err:
        return None, err
    return issue, None


def main():
    found = {}
    search_errors = []
    for query in QUERIES:
        q = f"{query} is:issue is:closed"
        path = f"/search/issues?q={quote(q)}&per_page=100"
        print(f"search: {q}")
        data, err = gh_api(path, timeout=90, default={"items": []})
        if err:
            search_errors.append({"query": q, "error": err})
            print(f"  error: {err.splitlines()[0]}")
            continue
        for item in data.get("items", []):
            repo_url = item.get("repository_url") or ""
            repo = repo_url.split("/repos/", 1)[-1] if "/repos/" in repo_url else None
            number = item.get("number")
            if not repo or not number:
                continue
            found.setdefault(
                (repo, number),
                {
                    "repo": repo,
                    "number": number,
                    "title": item.get("title"),
                    "url": item.get("html_url"),
                    "closedAt": item.get("closed_at"),
                    "queries": [],
                },
            )["queries"].append(query)
        time.sleep(0.4)

    raw_path = LOGS / "wide_issue_search_raw.json"
    save(
        raw_path,
        {
            "errors": search_errors,
            "count": len(found),
            "items": list(found.values()),
        },
    )
    print(f"wrote raw candidates: {raw_path} ({len(found)} issues)")

    repo_cache = {}
    rows = []
    keys = sorted(found)
    max_hydrate = 180
    for idx, key in enumerate(keys[:max_hydrate], start=1):
        repo, number = key
        print(f"[{idx}/{len(found)}] hydrate {repo} #{number}")
        issue, err = fetch_issue(repo, number)
        if err or not issue:
            rows.append({**found[key], "hydrateError": err, "score": 0})
            continue
        score, hits = score_issue(issue)
        if repo not in repo_cache:
            releases, rel_err = repo_release_assets(repo)
            hints = repo_tree_hints(repo)
            repo_cache[repo] = {"releases": releases, "releaseError": rel_err, "hints": hints}
            time.sleep(0.3)
        repo_info = repo_cache[repo]
        rows.append(
            {
                **found[key],
                "title": issue.get("title"),
                "url": issue.get("url") or found[key]["url"],
                "closedAt": issue.get("closedAt") or found[key]["closedAt"],
                "labels": [label.get("name") for label in issue.get("labels") or []],
                "author": (issue.get("author") or {}).get("login"),
                "score": score,
                "hits": hits,
                "releaseAssets": repo_info["releases"],
                "releaseError": repo_info["releaseError"],
                "repoHints": repo_info["hints"],
                "bodyPreview": (issue.get("body") or "")[:1200],
                "commentPreview": "\n\n".join((c.get("body") or "") for c in (issue.get("comments") or [])[:4])[:1600],
            }
        )
        if idx % 20 == 0:
            partial = sorted(rows, key=lambda row: (bool(row.get("repoHints", {}).get("has_gradle_build")), row.get("score", 0)), reverse=True)
            save(LOGS / "wide_issue_search.partial.json", {"errors": search_errors, "items": partial})
            print(f"  partial wrote {idx}/{min(len(keys), max_hydrate)}")
        time.sleep(0.1)

    rows.sort(key=lambda row: (bool(row.get("repoHints", {}).get("has_gradle_build")), row.get("score", 0)), reverse=True)
    out_json = LOGS / "wide_issue_search.json"
    out_json.write_text(json.dumps({"errors": search_errors, "items": rows}, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = []
    lines.append("# Wide Android crash issue search")
    lines.append("")
    lines.append(f"- Queries: {len(QUERIES)}")
    lines.append(f"- Unique issues: {len(rows)}")
    lines.append(f"- Search errors: {len(search_errors)}")
    lines.append("")
    for row in rows[:120]:
        assets = []
        for rel in row.get("releaseAssets") or []:
            assets.extend(asset["name"] for asset in rel.get("assets") or [])
        hint = row.get("repoHints") or {}
        build = []
        if hint.get("has_gradle_build"):
            build.append("gradle")
        if hint.get("has_gradlew"):
            build.append("gradlew")
        if hint.get("has_app_module"):
            build.append("app-module")
        lines.append(f"## score {row.get('score')} {row['repo']} #{row['number']} {row.get('title')}")
        lines.append(f"- url: {row.get('url')}")
        lines.append(f"- hits: {', '.join(row.get('hits') or [])}")
        lines.append(f"- release APKs: {', '.join(assets[:8]) if assets else 'none'}")
        lines.append(f"- build hints: {', '.join(build) if build else 'none'}")
        lines.append(f"- queries: {', '.join(sorted(set(row.get('queries') or [])))}")
        preview = " ".join(((row.get("bodyPreview") or "") + "\n" + (row.get("commentPreview") or "")).split())
        if preview:
            lines.append(f"- preview: {preview[:500]}")
        lines.append("")
    out_md = LOGS / "wide_issue_search.md"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out_json}")
    print(f"wrote {out_md}")
    print("\n".join(lines[:80]))


if __name__ == "__main__":
    main()
