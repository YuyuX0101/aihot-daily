#!/usr/bin/env python3
"""Merge X search dumps + non-x posts, filter by window and published dedup → candidates.json for the model."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_common import (  # noqa: E402
    load_json,
    norm_url,
    now_cst_iso,
    parse_iso,
    save_json,
    to_cst,
    workdir_from_env,
)


def extract_posts_from_x_dump(data: Any, group_id: str = "") -> list[dict]:
    posts: list[dict] = []
    if not isinstance(data, dict):
        return posts
    # Unwrap common MCP / tool envelopes
    if "data" in data and isinstance(data["data"], list):
        raw_posts = data["data"]
        includes = data.get("includes") or {}
    elif "result" in data and isinstance(data["result"], dict) and "data" in data["result"]:
        raw_posts = data["result"]["data"]
        includes = (data["result"].get("includes") or {})
    else:
        # maybe a list at top after stripping fences — ignore
        return posts

    users = {}
    for u in includes.get("users") or []:
        if isinstance(u, dict) and u.get("id"):
            users[str(u["id"])] = u

    for p in raw_posts:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or "")
        if not pid:
            continue
        author_id = str(p.get("author_id") or "")
        user = users.get(author_id) or {}
        username = user.get("username") or p.get("username") or "unknown"
        text = p.get("text") or ""
        note = p.get("note_tweet") or p.get("note_post") or {}
        if isinstance(note, dict) and note.get("text"):
            text = note["text"]
        urls = []
        ents = p.get("entities") or {}
        for u in ents.get("urls") or []:
            if isinstance(u, dict):
                urls.append(u.get("expanded_url") or u.get("url"))
        posts.append(
            {
                "id": pid,
                "text": text,
                "created_at": p.get("created_at"),
                "author": f"@{username}" if not str(username).startswith("@") else username,
                "url": p.get("url") or f"https://x.com/{username}/status/{pid}",
                "public_metrics": p.get("public_metrics") or {},
                "expanded_urls": [u for u in urls if u],
                "source": f"x:{group_id}" if group_id else "x",
                "raw_group": group_id,
            }
        )
    return posts


def load_all_x_dumps(raw_dir: Path) -> list[dict]:
    posts: list[dict] = []
    for p in sorted(raw_dir.glob("x_*.json")) + sorted(raw_dir.glob("b*.txt")) + sorted(raw_dir.glob("d*.txt")):
        # Prefer json; txt may be MCP envelopes with leading garbage
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        # Find first JSON object
        start = text.find("{")
        if start < 0:
            continue
        try:
            data = json.loads(text[start:])
        except Exception:
            # try truncated: find last }
            end = text.rfind("}")
            if end <= start:
                continue
            try:
                data = json.loads(text[start : end + 1])
            except Exception:
                continue
        gid = p.stem
        posts.extend(extract_posts_from_x_dump(data, gid))
    return posts


def in_window(created_at: str | None, ws, we) -> bool:
    if not created_at:
        return False
    try:
        dt = to_cst(parse_iso(str(created_at)))
    except Exception:
        return False
    return ws <= dt <= we


def is_dup(post: dict, ids: set[str], urls: set[str], titles: set[str]) -> str | None:
    pid = str(post.get("id") or "")
    bare = pid.split(":")[-1]
    if pid in ids or bare in ids or f"builder:{bare}" in ids or f"deal:{bare}" in ids:
        return "id"
    for u in [post.get("url"), *(post.get("expanded_urls") or [])]:
        nu = norm_url(u)
        if nu and nu in urls:
            return "url"
    title = (post.get("title") or "").strip()
    if title and title in titles:
        return "title"
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-builder", type=int, default=80)
    ap.add_argument("--max-deals", type=int, default=80)
    args = ap.parse_args()

    w = workdir_from_env()
    raw = w / "raw"
    ws = to_cst(parse_iso((w / "start_time.txt").read_text().strip()))
    we = to_cst(parse_iso((w / "window_end.txt").read_text().strip()))
    dedup = load_json(raw / "published-dedup.json") or {}
    ids = set(map(str, dedup.get("ids") or []))
    urls = set(dedup.get("urls") or [])
    titles = set(dedup.get("titles") or [])

    x_posts = load_all_x_dumps(raw)
    non_x = load_json(raw / "non_x_candidates.json") or {}
    posts = x_posts + list(non_x.get("posts") or [])

    builder: list[dict] = []
    deals: list[dict] = []
    rejected: list[dict] = []
    seen: set[str] = set()

    for post in posts:
        pid = str(post.get("id") or "")
        if not pid or pid in seen:
            continue
        seen.add(pid)
        if post.get("_error"):
            rejected.append({"id": pid, "reason": "fetch_error", "detail": post.get("_error")})
            continue
        if not in_window(post.get("created_at"), ws, we):
            # fxtwitter may only have timestamp
            ts = post.get("created_timestamp")
            if ts:
                from datetime import datetime
                from zoneinfo import ZoneInfo

                dt = datetime.fromtimestamp(ts, tz=ZoneInfo("Asia/Shanghai"))
                if not (ws <= dt <= we):
                    rejected.append({"id": pid, "reason": "out_of_window"})
                    continue
                post = {**post, "created_at": dt.isoformat()}
            else:
                rejected.append({"id": pid, "reason": "out_of_window_or_no_time"})
                continue
        reason = is_dup(post, ids, urls, titles)
        if reason:
            rejected.append({"id": pid, "reason": f"dup_{reason}"})
            continue

        # channel hint
        src = str(post.get("source") or "")
        hint = post.get("channel_hint")
        text = (post.get("text") or "") + " " + (post.get("title") or "")
        deals_kw = re.search(
            r"credits|free|promo|羊毛|额度|兑换码|限免|hackathon|student program|赠码|试用",
            text,
            re.I,
        )
        if hint == "deals" or src.startswith("x:d") or src.startswith("fxtwitter") or (deals_kw and hint != "builder"):
            channel = "deals"
        else:
            channel = "builder"

        compact = {
            "id": pid if ":" in pid else pid,
            "author": post.get("author"),
            "created_at": post.get("created_at"),
            "url": post.get("url"),
            "text": (post.get("text") or post.get("title") or "")[:1200],
            "expanded_urls": post.get("expanded_urls") or ([post.get("url")] if post.get("url") else []),
            "public_metrics": post.get("public_metrics") or {},
            "source": src,
            "channel_hint": channel,
        }
        if channel == "deals":
            deals.append(compact)
        else:
            builder.append(compact)

    # Prefer higher engagement roughly
    def score(p: dict) -> int:
        m = p.get("public_metrics") or {}
        return int(m.get("like_count") or 0) + 2 * int(m.get("retweet_count") or 0) + int(m.get("bookmark_count") or 0)

    builder.sort(key=score, reverse=True)
    deals.sort(key=score, reverse=True)
    builder = builder[: args.max_builder]
    deals = deals[: args.max_deals]

    out = {
        "generated_at": now_cst_iso(),
        "window_start": ws.isoformat(),
        "window_end": we.isoformat(),
        "builder_candidates": builder,
        "deals_candidates": deals,
        "rejected_count": len(rejected),
        "stats": {
            "x_posts_parsed": len(x_posts),
            "non_x_posts": len(non_x.get("posts") or []),
            "builder_kept": len(builder),
            "deals_kept": len(deals),
        },
        "model_instructions": {
            "pick_builder": "Pick 3–8 best first-hand demos/playable/open-source/tips; 0 OK. Write Chinese title as 作品名：用途 and summary 40–90 汉字. verification_tags only from aihot_repost/unverified_upstream/untested/hearsay/author_claim. Typical [author_claim, untested]. Do not invent links.",
            "pick_deals": "Only window-new verifiable offers (A free credits / B regional price / C new perk). Open official page. Fill deal.threshold/deadline/regions/restrictions. Reject hearsay-only aggregators, resellers, already-published deals.",
            "output_file": "selected.json",
            "output_schema": {
                "builders": ["feed item fields with id like builder:<status_id>"],
                "deals": ["feed item fields with id like deal:<status_id> plus deal object"],
            },
        },
    }
    # Keep a short rejected sample for debugging failures only
    out["rejected_sample"] = rejected[:30]
    save_json(w / "candidates.json", out)
    save_json(w / "raw" / "filter_rejected.json", rejected)
    print(
        json.dumps(
            {
                "ok": True,
                "builder": len(builder),
                "deals": len(deals),
                "rejected": len(rejected),
                "out": str(w / "candidates.json"),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
