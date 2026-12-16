#!/usr/bin/env python3
"""Emit fixed X search plan for the current window (for MCP or grok CLI)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_common import load_queries, parse_iso, to_cst, workdir_from_env  # noqa: E402


def window_start_utc_iso(ws: str) -> str:
    dt = to_cst(parse_iso(ws)).astimezone(__import__("datetime").timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["all", "builder", "deals"], default="all")
    args = ap.parse_args()
    w = workdir_from_env()
    ws = (w / "start_time.txt").read_text().strip()
    q = load_queries()
    defaults = q.get("x_search_defaults") or {}
    start_utc = window_start_utc_iso(ws)

    groups = []
    if args.kind in ("all", "builder"):
        groups.extend({"channel": "builder", **g} for g in q.get("builder_queries") or [])
    if args.kind in ("all", "deals"):
        groups.extend({"channel": "deals", **g} for g in q.get("deals_official_queries") or [])
        groups.extend({"channel": "deals", **g} for g in q.get("deals_keyword_queries") or [])

    plan = {
        "window_start_cst": ws,
        "start_time_utc": start_utc,
        "sort_order": defaults.get("sort_order", "recency"),
        "max_results": defaults.get("max_results", 25),
        "post_fields": defaults.get("post_fields"),
        "expansions": defaults.get("expansions"),
        "user_fields": defaults.get("user_fields"),
        "instructions": [
            "Use free public connectors/x searchPostsAll (query=..., start_time=start_time_utc, sort_order=recency, max_results=25).",
            "Do not use user-x plugin or paid X API credits. Prefer grok CLI only if present this run.",
            "Paginate with pagination_token / next_token until window covered or empty.",
            "Save each group dump under workdir/raw/x_<id>.json (raw MCP/CLI JSON).",
            "Do not invent extra broad queries beyond this plan.",
        ],
        "groups": groups,
    }
    out = w / "raw" / "x_search_plan.json"
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(out), "groups": len(groups), "start_time_utc": start_utc}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
