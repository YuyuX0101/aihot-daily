#!/usr/bin/env python3
"""Shared helpers for aihot halfday scripts."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

CST = ZoneInfo("Asia/Shanghai")
REPO = Path(os.environ.get("AIHOT_REPO", "/workspace/aihot-daily-prod")).resolve()
RADAR_FEEDS = Path(os.environ.get("AIHOT_RADAR_FEEDS", "/workspace/daily-radar/feeds")).resolve()
PROD_FEEDS = REPO / "data" / "feeds"
EDITIONS = REPO / "data" / "editions"
HALFDAY_DIR = Path(__file__).resolve().parent
QUERIES_PATH = HALFDAY_DIR / "queries.json"
ASKPASS = HALFDAY_DIR / "git-askpass.sh"
SITE = "https://aihot.travisyy.top"
ALLOWED_TAGS = {"aihot_repost", "unverified_upstream", "untested", "hearsay", "author_claim"}
FORBIDDEN_TAGS = {"verified", "page_reachable"}
URL_KEYS = ("source_url", "playable_url", "repo_url")
HAN_RE = re.compile(r"[\u4e00-\u9fff\u3040-\u30ff]")


def now_cst() -> datetime:
    return datetime.now(CST).replace(microsecond=0)


def now_cst_iso() -> str:
    return now_cst().isoformat()


def load_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def norm_url(u: Any) -> str | None:
    if not u:
        return None
    u = str(u).strip()
    if not u:
        return None
    p = urlparse(u)
    host = (p.netloc or "").lower().removeprefix("www.")
    path = p.path.rstrip("/")
    if not p.scheme or not host:
        return None
    return f"{p.scheme}://{host}{path}"


def han_len(s: str) -> int:
    return len(HAN_RE.findall(s or ""))


def parse_iso(s: str) -> datetime:
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=CST)
    return dt


def to_cst(dt: datetime) -> datetime:
    return dt.astimezone(CST)


def workdir_from_env() -> Path:
    w = os.environ.get("AIHOT_HALFDAY_WORKDIR")
    if not w:
        raise SystemExit("AIHOT_HALFDAY_WORKDIR is required")
    p = Path(w)
    p.mkdir(parents=True, exist_ok=True)
    (p / "raw").mkdir(exist_ok=True)
    (p / "backup").mkdir(exist_ok=True)
    return p


def load_queries() -> dict:
    return load_json(QUERIES_PATH, {})


def edition_date_today() -> str:
    return now_cst().date().isoformat()
