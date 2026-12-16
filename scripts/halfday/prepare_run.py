#!/usr/bin/env python3
"""Prepare a halfday run workdir: window, git pull, backups. Does not change feeds."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_common import (  # noqa: E402
    CST,
    PROD_FEEDS,
    RADAR_FEEDS,
    REPO,
    edition_date_today,
    load_json,
    now_cst,
    now_cst_iso,
    save_json,
    workdir_from_env,
)


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(REPO), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def last_window_end(edition_date: str) -> str:
    """Prefer previous run's window_end from radar/prod source_meta or sibling workdirs."""
    # Morning: previous evening of yesterday; Evening: morning of today.
    hour = now_cst().hour
    if hour < 16:
        # morning slot ~10:00 → window starts at last evening (~22:00 yesterday)
        default = (now_cst().replace(hour=22, minute=0, second=0) - timedelta(days=1)).isoformat()
    else:
        # evening slot ~22:00 → window starts at morning (~10:00 today)
        default = now_cst().replace(hour=10, minute=0, second=0).isoformat()

    candidates: list[str] = []
    for root in (PROD_FEEDS, RADAR_FEEDS):
        for ch in ("builder", "deals"):
            p = root / f"{edition_date}-{ch}.json"
            d = load_json(p)
            if isinstance(d, dict):
                sm = d.get("source_meta") or {}
                for k in ("window_end", "evening_window_start", "morning_window_end"):
                    if sm.get(k):
                        candidates.append(str(sm[k]))
    # yesterday builder window_end
    yday = (now_cst().date() - timedelta(days=1)).isoformat()
    for root in (PROD_FEEDS, RADAR_FEEDS):
        p = root / f"{yday}-builder.json"
        d = load_json(p)
        if isinstance(d, dict):
            sm = d.get("source_meta") or {}
            if sm.get("window_end"):
                candidates.append(str(sm["window_end"]))
            if sm.get("evening_window_end"):
                candidates.append(str(sm["evening_window_end"]))

    # Prefer the newest timestamp that is still before now
    parsed = []
    for c in candidates:
        try:
            from lib_common import parse_iso, to_cst

            dt = to_cst(parse_iso(c))
            if dt < now_cst():
                parsed.append(dt)
        except Exception:
            continue
    if not parsed:
        return default
    return max(parsed).isoformat()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--edition-date", default=edition_date_today())
    ap.add_argument("--slot", choices=["auto", "morning", "evening"], default="auto")
    ap.add_argument("--window-start", default="")
    ap.add_argument("--skip-git-pull", action="store_true")
    args = ap.parse_args()

    w = workdir_from_env()
    ed = args.edition_date
    hour = now_cst().hour
    slot = args.slot
    if slot == "auto":
        slot = "morning" if hour < 16 else "evening"

    if not args.skip_git_pull:
        fetch = git("fetch", "origin", "main", check=False)
        if fetch.returncode != 0:
            print("WARN git fetch failed:", (fetch.stderr or "")[:300], file=sys.stderr)
        else:
            # Fast-forward only if clean
            status = git("status", "--porcelain", check=False)
            if status.stdout.strip():
                print("WARN worktree dirty; not resetting. Status:\n", status.stdout[:500])
            else:
                git("checkout", "main", check=False)
                git("merge", "--ff-only", "origin/main", check=False)

    ws = args.window_start or last_window_end(ed)
    we = now_cst_iso()
    (w / "start_time.txt").write_text(ws + "\n", encoding="utf-8")
    (w / "window_end.txt").write_text(we + "\n", encoding="utf-8")
    (w / "edition_date.txt").write_text(ed + "\n", encoding="utf-8")
    (w / "slot.txt").write_text(slot + "\n", encoding="utf-8")

    # Backup today's feeds if present
    for ch in ("builder", "deals", "daily-from-api"):
        for root, label in ((PROD_FEEDS, "prod"), (RADAR_FEEDS, "radar")):
            src = root / f"{ed}-{ch}.json"
            if src.exists():
                dst = w / "backup" / f"{label}-{ed}-{ch}.json"
                dst.write_bytes(src.read_bytes())

    head = git("rev-parse", "HEAD", check=False)
    meta = {
        "edition_date": ed,
        "slot": slot,
        "window_start": ws,
        "window_end": we,
        "repo": str(REPO),
        "workdir": str(w),
        "git_head": (head.stdout or "").strip(),
        "prepared_at": now_cst_iso(),
    }
    save_json(w / "run_meta.json", meta)
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
