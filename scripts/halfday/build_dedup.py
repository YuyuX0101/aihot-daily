#!/usr/bin/env python3
"""Build published id/url/title dedup set from radar feeds, prod feeds, and editions."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_common import (  # noqa: E402
    EDITIONS,
    PROD_FEEDS,
    RADAR_FEEDS,
    URL_KEYS,
    norm_url,
    save_json,
    workdir_from_env,
)


def collect(roots: list[Path]) -> dict:
    ids: set[str] = set()
    urls: set[str] = set()
    titles: set[str] = set()
    deals: list[dict] = []

    for root in roots:
        if not root.exists():
            continue
        for p in root.glob("*.json"):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            items: list[dict] = []
            ch = None
            date = None
            if isinstance(data, dict) and "items" in data:
                items = data.get("items") or []
                ch = data.get("channel")
                date = data.get("edition_date") or p.stem
            elif isinstance(data, dict) and "channels" in data:
                date = data.get("edition_date") or p.stem
                for cname, bucket in (data.get("channels") or {}).items():
                    for it in (bucket or {}).get("items") or []:
                        if isinstance(it, dict):
                            items.append({**it, "_channel": cname, "_date": date})
            else:
                continue
            for it in items:
                if not isinstance(it, dict):
                    continue
                iid = it.get("id")
                if iid:
                    ids.add(str(iid))
                    # also bare numeric id for X posts
                    s = str(iid)
                    if s.startswith("builder:") or s.startswith("deal:"):
                        ids.add(s.split(":", 1)[1])
                if it.get("title"):
                    titles.add(str(it["title"]).strip())
                rec_urls = []
                for k in URL_KEYS:
                    u = norm_url(it.get(k))
                    if u:
                        urls.add(u)
                        rec_urls.append(u)
                channel = it.get("_channel") or ch
                if channel == "deals" or str(iid or "").startswith("deal:"):
                    deals.append(
                        {
                            "id": iid,
                            "title": it.get("title"),
                            "date": it.get("_date") or date,
                            "urls": rec_urls,
                        }
                    )
    return {
        "ids": sorted(ids),
        "urls": sorted(urls),
        "titles": sorted(titles),
        "published_deals": deals,
        "id_count": len(ids),
        "url_count": len(urls),
        "title_count": len(titles),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    w = workdir_from_env()
    out = Path(args.out) if args.out else w / "raw" / "published-dedup.json"
    data = collect([RADAR_FEEDS, PROD_FEEDS, EDITIONS])
    save_json(out, data)
    print(
        json.dumps(
            {
                "out": str(out),
                "ids": data["id_count"],
                "urls": data["url_count"],
                "titles": data["title_count"],
                "deals": len(data["published_deals"]),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
