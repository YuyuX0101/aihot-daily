#!/usr/bin/env python3
"""Append model-selected builders/deals into today's feeds without overwriting existing items."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_common import (  # noqa: E402
    ALLOWED_TAGS,
    PROD_FEEDS,
    RADAR_FEEDS,
    URL_KEYS,
    edition_date_today,
    han_len,
    load_json,
    norm_url,
    now_cst_iso,
    save_json,
    workdir_from_env,
)


EMPTY_DEALS_MSG = "本次未找到同时满足最近12小时新鲜度与可核验要求的新优惠（不等于全网无优惠）。"


def ensure_base(channel: str, ed: str) -> dict:
    path = PROD_FEEDS / f"{ed}-{channel}.json"
    if path.exists():
        return load_json(path)
    return {
        "schema_version": "1.0",
        "edition_date": ed,
        "channel": channel,
        "source": "halfday-script",
        "generated_at": now_cst_iso(),
        "items": [],
        "channel_meta": {"empty_message": EMPTY_DEALS_MSG} if channel == "deals" else {},
        "source_meta": {},
    }


def validate_item(it: dict, channel: str) -> None:
    assert it.get("id"), "missing id"
    assert it.get("title"), "missing title"
    summary = it.get("summary") or ""
    n = han_len(summary)
    if summary and not (40 <= n <= 150):
        raise AssertionError(f"summary han_len {n} out of 40–150 for {it.get('id')}")
    tags = set(it.get("verification_tags") or [])
    if not tags:
        it["verification_tags"] = ["author_claim", "untested"]
        tags = set(it["verification_tags"])
    if not tags <= ALLOWED_TAGS:
        raise AssertionError(f"bad tags {tags} for {it.get('id')}")
    if channel == "deals" and "deal" not in it:
        raise AssertionError(f"deals item missing deal object: {it.get('id')}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selected", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--edition-date", default="")
    args = ap.parse_args()

    w = workdir_from_env()
    ed = args.edition_date or (w / "edition_date.txt").read_text().strip() or edition_date_today()
    selected_path = Path(args.selected) if args.selected else w / "selected.json"
    if not selected_path.exists():
        print(json.dumps({"ok": False, "error": f"missing {selected_path}"}, ensure_ascii=False))
        return 1
    selected = load_json(selected_path) or {}
    dedup = load_json(w / "raw" / "published-dedup.json") or {}
    dids = set(map(str, dedup.get("ids") or []))
    durls = set(dedup.get("urls") or [])
    dtitles = set(dedup.get("titles") or [])
    we = (w / "window_end.txt").read_text().strip()
    ws = (w / "start_time.txt").read_text().strip()
    slot = (w / "slot.txt").read_text().strip() if (w / "slot.txt").exists() else "unknown"
    now = now_cst_iso()

    counts = {}
    for channel, key in (("builder", "builders"), ("deals", "deals")):
        cur = ensure_base(channel, ed)
        # Prefer prod; verify radar matches when both exist
        radar = load_json(RADAR_FEEDS / f"{ed}-{channel}.json")
        if radar and radar.get("items") is not None and cur.get("items") is not None:
            # if diverge, keep the longer (append-safe preference to prod)
            if len(radar.get("items") or []) > len(cur.get("items") or []):
                cur = radar
        old = list(cur.get("items") or [])
        added = []
        for it in selected.get(key) or []:
            if not isinstance(it, dict):
                continue
            urls = [norm_url(it.get(k)) for k in URL_KEYS if it.get(k)]
            urls = [u for u in urls if u]
            iid = str(it["id"])
            if iid in dids or any(u in durls for u in urls) or (it.get("title") in dtitles):
                print("skip dup", iid)
                continue
            # also skip if already in today's file
            if any(str(x.get("id")) == iid for x in old):
                print("skip already in today", iid)
                continue
            rec = dict(it)
            rec.setdefault("verification_tags", ["author_claim", "untested"])
            rec["verified_at"] = now
            validate_item(rec, channel)
            # normalize id prefixes
            if channel == "builder" and not str(rec["id"]).startswith("builder:"):
                if str(rec["id"]).isdigit():
                    rec["id"] = f"builder:{rec['id']}"
            if channel == "deals" and not str(rec["id"]).startswith("deal:"):
                if re_digit(rec["id"]):
                    rec["id"] = f"deal:{rec['id']}"
            added.append(rec)
            dids.add(str(rec["id"]))
            for u in urls:
                durls.add(u)
            if rec.get("title"):
                dtitles.add(rec["title"])

        out = dict(cur)
        out["generated_at"] = now
        out["items"] = old + added
        assert out["items"][: len(old)] == old
        sm = dict(cur.get("source_meta") or {})
        sm.update(
            {
                "window_start": ws,
                "window_end": we,
                "slot": slot,
                "halfday_script": True,
                f"{slot}_added": len(added),
                f"{slot}_item_count_before": len(old),
                "ingest_note": f"{slot} append {ed}: added {len(added)} {channel}; kept prior {len(old)} untouched.",
            }
        )
        out["source_meta"] = sm
        if channel == "deals" and not out["items"]:
            out.setdefault("channel_meta", {})["empty_message"] = EMPTY_DEALS_MSG

        dest_w = w / f"{ed}-{channel}.json"
        save_json(dest_w, out)
        if not args.dry_run:
            save_json(PROD_FEEDS / f"{ed}-{channel}.json", out)
            save_json(RADAR_FEEDS / f"{ed}-{channel}.json", out)
        counts[channel] = {"before": len(old), "added": len(added), "after": len(out["items"])}

    summary = {
        "ok": True,
        "edition_date": ed,
        "dry_run": args.dry_run,
        "counts": counts,
        "added_total": sum(c["added"] for c in counts.values()),
    }
    save_json(w / "append_result.json", summary)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


def re_digit(s) -> bool:
    return str(s).isdigit()


if __name__ == "__main__":
    raise SystemExit(main())
