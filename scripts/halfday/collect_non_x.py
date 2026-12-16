#!/usr/bin/env python3
"""Collect non-X candidates: HN Algolia, V2EX, and FxTwitter timelines for deal accounts."""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_common import (  # noqa: E402
    load_json,
    load_queries,
    now_cst_iso,
    parse_iso,
    save_json,
    to_cst,
    workdir_from_env,
)

UA = "curl/8.0 aihot-halfday"


def http_json(url: str, timeout: int = 25):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace") or "{}")


def fetch_fxtwitter(handle: str, since_ts: float, max_pages: int = 3) -> list[dict]:
    allt: dict[str, dict] = {}
    cursor = None
    for _ in range(max_pages):
        url = f"https://api.fxtwitter.com/2/profile/{handle}/statuses?count=40&with_replies=0&groupthreads=0"
        if cursor:
            url += "&cursor=" + urllib.parse.quote(cursor)
        try:
            d = http_json(url)
        except Exception as e:
            return [{"_error": str(e), "_handle": handle}]
        code = d.get("code", 200)
        if code not in (200, 204):
            return [{"_error": f"API code {code}", "_handle": handle}]
        posts = d.get("tweets") or d.get("status") or d.get("results") or []
        if isinstance(posts, dict):
            posts = posts.get("timeline") or []
        # FxTwitter shapes vary; also try nested
        if not posts and isinstance(d.get("timeline"), list):
            posts = d["timeline"]
        for t in posts:
            if not isinstance(t, dict):
                continue
            # normalize
            tid = str(t.get("id") or t.get("id_str") or "")
            if not tid:
                continue
            author = t.get("author") or {}
            screen = (author.get("screen_name") or author.get("username") or handle).lstrip("@")
            created_ts = t.get("created_timestamp")
            created_at = t.get("created_at")
            if created_ts is None and created_at:
                try:
                    created_ts = parse_iso(created_at).timestamp()
                except Exception:
                    created_ts = 0
            text = t.get("text") or t.get("full_text") or ""
            allt[tid] = {
                "id": tid,
                "text": text,
                "created_at": created_at,
                "created_timestamp": created_ts,
                "author": screen,
                "url": f"https://x.com/{screen}/status/{tid}",
                "source": "fxtwitter",
                "handle": handle,
            }
        cursor = (d.get("cursor") or {}).get("bottom")
        own_ts = [p.get("created_timestamp") or 0 for p in allt.values()]
        if not posts or not cursor:
            break
        if own_ts and min(own_ts) < since_ts:
            break
        time.sleep(1.0)
    return list(allt.values())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-fxtwitter", action="store_true")
    ap.add_argument("--skip-hn", action="store_true")
    ap.add_argument("--skip-v2ex", action="store_true")
    args = ap.parse_args()

    w = workdir_from_env()
    q = load_queries()
    ws = parse_iso((w / "start_time.txt").read_text().strip())
    we = parse_iso((w / "window_end.txt").read_text().strip())
    since_ts = ws.timestamp()
    out_posts: list[dict] = []
    errors: list[dict] = []

    if not args.skip_hn:
        for key, url in (q.get("non_x") or {}).items():
            if not key.startswith("hackernews"):
                continue
            try:
                data = http_json(url)
                save_json(w / "raw" / f"{key}.json", data)
                for hit in data.get("hits") or []:
                    created = hit.get("created_at")
                    if not created:
                        continue
                    dt = to_cst(parse_iso(created.replace("Z", "+00:00")))
                    if not (ws <= dt <= we):
                        continue
                    out_posts.append(
                        {
                            "id": f"hn:{hit.get('objectID')}",
                            "title": hit.get("title"),
                            "text": hit.get("title") or "",
                            "created_at": created,
                            "author": hit.get("author"),
                            "url": hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
                            "source": key,
                            "channel_hint": "builder",
                        }
                    )
            except Exception as e:
                errors.append({"source": key, "error": str(e)})

    if not args.skip_v2ex:
        for key in ("v2ex_latest", "v2ex_hot"):
            url = (q.get("non_x") or {}).get(key)
            if not url:
                continue
            try:
                data = http_json(url)
                save_json(w / "raw" / f"{key}.json", data)
                rows = data if isinstance(data, list) else data.get("topics") or []
                for row in rows:
                    # V2EX created is unix seconds
                    created = row.get("created")
                    if created is None:
                        continue
                    dt = datetime.fromtimestamp(int(created), tz=timezone.utc).astimezone(ws.tzinfo)
                    if not (ws <= dt <= we):
                        continue
                    out_posts.append(
                        {
                            "id": f"v2ex:{row.get('id')}",
                            "title": row.get("title"),
                            "text": (row.get("content") or "")[:500],
                            "created_at": dt.isoformat(),
                            "author": (row.get("member") or {}).get("username"),
                            "url": row.get("url"),
                            "source": key,
                            "channel_hint": "deals" if any(k in (row.get("title") or "") for k in ("羊毛", "优惠", "免费", "额度", "credits")) else "builder",
                        }
                    )
            except Exception as e:
                errors.append({"source": key, "error": str(e)})

    if not args.skip_fxtwitter:
        for handle in q.get("deals_fxtwitter_accounts") or []:
            posts = fetch_fxtwitter(handle, since_ts)
            if posts and posts[0].get("_error"):
                errors.append(posts[0])
                continue
            for p in posts:
                ts = p.get("created_timestamp") or 0
                if ts and ts < since_ts:
                    continue
                # also upper bound
                if ts and ts > we.timestamp():
                    continue
                p["channel_hint"] = "deals"
                out_posts.append(p)
            time.sleep(0.4)

    payload = {
        "collected_at": now_cst_iso(),
        "window_start": ws.isoformat(),
        "window_end": we.isoformat(),
        "count": len(out_posts),
        "errors": errors,
        "posts": out_posts,
    }
    save_json(w / "raw" / "non_x_candidates.json", payload)
    print(json.dumps({"ok": True, "count": len(out_posts), "errors": len(errors), "out": str(w / "raw" / "non_x_candidates.json")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
