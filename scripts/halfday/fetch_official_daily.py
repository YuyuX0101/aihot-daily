#!/usr/bin/env python3
"""Fetch official AIHOT daily via public API.

Writes the raw API report to data/feeds/{date}-daily-from-api.json (historical shape:
schemaVersion + report), mirrored under /workspace/daily-radar/feeds/.
Uses only GET https://aihot.news/api/v1/dailies/latest and /api/v1/dailies/{date}.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_common import (  # noqa: E402
    PROD_FEEDS,
    RADAR_FEEDS,
    REPO,
    edition_date_today,
    load_json,
    now_cst_iso,
    save_json,
    workdir_from_env,
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=edition_date_today())
    ap.add_argument("--dry-run", action="store_true", help="Write only to workdir, not prod/radar feeds")
    ap.add_argument("--skip-if-exists", action="store_true", help="Skip when today's raw daily-from-api already has a report")
    args = ap.parse_args()

    w = workdir_from_env()
    ed = args.date
    prod_path = PROD_FEEDS / f"{ed}-daily-from-api.json"
    radar_path = RADAR_FEEDS / f"{ed}-daily-from-api.json"

    if args.skip_if_exists and prod_path.exists():
        existing = load_json(prod_path) or {}
        has = bool(existing.get("report") or existing.get("items"))
        if has:
            save_json(w / "raw" / f"daily-{ed}.json", existing)
            if existing.get("report"):
                n = sum(len(sec.get("items") or []) for sec in (existing.get("report") or {}).get("sections") or [])
            else:
                n = len(existing.get("items") or [])
            print(
                json.dumps(
                    {
                        "skipped": True,
                        "reason": "already_exists",
                        "path": str(prod_path),
                        "shape": "raw_report" if existing.get("report") else "feed",
                        "sections_or_items": n,
                    },
                    ensure_ascii=False,
                )
            )
            return 0

    sys.path.insert(0, str(REPO))
    from tools.aihot_pipeline.aihot_http import fetch_daily_report  # noqa: E402
    from tools.aihot_pipeline.convert_aihot import official_report_to_daily_feed  # noqa: E402

    report, evidence = fetch_daily_report(ed, base_url="https://aihot.news")
    ev = dataclasses.asdict(evidence)
    if not evidence.ok:
        save_json(w / "raw" / f"daily-{ed}-evidence.json", ev)
        print(json.dumps({"ok": False, "evidence": ev}, ensure_ascii=False))
        return 1

    # Historical on-disk shape used by past halfday runs
    raw_wrapper = {"schemaVersion": report.get("schemaVersion") or "1", "report": report}
    feed = official_report_to_daily_feed(report, generated_at=now_cst_iso(), evidence=ev)

    save_json(w / "raw" / f"daily-{ed}.json", raw_wrapper)
    save_json(w / "raw" / f"daily-{ed}-feed.json", feed)
    save_json(w / "raw" / f"daily-{ed}-evidence.json", ev)

    if not args.dry_run:
        PROD_FEEDS.mkdir(parents=True, exist_ok=True)
        RADAR_FEEDS.mkdir(parents=True, exist_ok=True)
        save_json(prod_path, raw_wrapper)
        save_json(radar_path, raw_wrapper)

    print(
        json.dumps(
            {
                "ok": True,
                "edition_date": ed,
                "item_count": evidence.item_count,
                "feed_items": len(feed.get("items") or []),
                "dry_run": args.dry_run,
                "request_url": evidence.request_url,
                "workdir_raw": str(w / "raw" / f"daily-{ed}.json"),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
