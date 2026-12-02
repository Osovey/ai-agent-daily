#!/usr/bin/env python3
"""
Local publish helper used by Antigravity scheduled automation:
1. Records cited URLs from the new digest into state/seen.json
2. Rebuilds README.md, docs/, and docs/feed.xml for Osovey/ai-agent-daily
3. Stages ONLY public tracked outputs (never xhs-drafts/), commits, and pushes to origin main
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_PATH = ROOT / "state" / "seen.json"
DEFAULT_REPO = "Osovey/ai-agent-daily"


def beijing_today() -> dt.date:
    tz = dt.timezone(dt.timedelta(hours=8))
    return dt.datetime.now(tz).date()


def run(cmd: list[str], env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(ROOT), env=env, text=True, capture_output=True, check=check)


def record_seen_from_file(md_path: Path) -> int:
    if not md_path.exists():
        return 0
    content = md_path.read_text(encoding="utf-8")
    cited = re.findall(r"https?://[^\s\)\]>\"']+", content)
    existing = []
    if STATE_PATH.exists():
        try:
            existing = json.loads(STATE_PATH.read_text(encoding="utf-8")).get("seen_urls", [])
        except Exception:
            existing = []
    merged = existing + [u for u in cited if u and u not in existing]
    merged = merged[-800:]
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps({"seen_urls": merged}, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(cited)


def main():
    parser = argparse.ArgumentParser(description="Rebuild site and safely push public outputs to GitHub.")
    parser.add_argument("--mode", choices=["daily", "weekly"], default="daily")
    parser.add_argument("--date", default=beijing_today().isoformat(), help="Beijing date YYYY-MM-DD")
    parser.add_argument("--no-push", action="store_true", help="Build and verify without committing/pushing")
    args = parser.parse_args()

    d = dt.date.fromisoformat(args.date)
    if args.mode == "weekly":
        y, w, _ = d.isocalendar()
        tag_key = f"{y}-W{w:02d}"
        target_md = ROOT / "weekly" / f"{tag_key}.md"
    else:
        tag_key = args.date
        target_md = ROOT / "daily" / args.date[:7] / f"{args.date}.md"

    if not target_md.exists():
        print(f"[INFO] Target markdown not found ({target_md}); nothing to publish.")
        return

    # 1. Record cited URLs for deduplication
    added = record_seen_from_file(target_md)
    print(f"Recorded {added} cited URLs from {target_md.relative_to(ROOT)}")

    # 2. Rebuild README.md, docs/, and feed.xml
    env = os.environ.copy()
    env.setdefault("GITHUB_REPOSITORY", DEFAULT_REPO)
    res = run([sys.executable, str(ROOT / "scripts" / "build_site.py")], env=env)
    print(res.stdout.strip())

    if args.no_push:
        print("[INFO] --no-push set; skipping git commit and push.")
        return

    # 3. Stage ONLY public outputs (xhs-drafts/ is never staged)
    for rel in ["README.md", "daily", "weekly", "docs", "state/seen.json"]:
        p = ROOT / rel
        if p.exists():
            run(["git", "add", rel])

    diff_check = run(["git", "diff", "--cached", "--quiet"], check=False)
    if diff_check.returncode == 0:
        print("No public changes to commit.")
        return

    msg = f"chore({args.mode}): publish {tag_key} via local deep research"
    run(["git", "commit", "-m", msg])
    pull_res = run(["git", "pull", "--rebase", "origin", "main"], check=False)
    if pull_res.returncode != 0:
        print(f"[WARN] git pull --rebase output: {pull_res.stderr.strip()}", file=sys.stderr)
    push_res = run(["git", "push", "origin", "main"])
    print(f"Published {tag_key} -> origin/main ({msg})")
    if push_res.stderr.strip():
        print(push_res.stderr.strip())


if __name__ == "__main__":
    main()
