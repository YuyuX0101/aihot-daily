"""Independent X feed. Offline builds import existing attributions, never call X."""
from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .paths import REPO_ROOT

PEOPLE = {
    "thsottiaux": "Tibo",
    "sama": "Sam Altman",
    "karpathy": "Andrej Karpathy",
    "adocomplete": "Ado Kukic",
    "sundarpichai": "Sundar Pichai",
    "fchollet": "François Chollet",
    "poteto": "Lauren Tan",
    "rohanpaul_ai": "Rohan Paul",
}
POST = re.compile(r"https://(?:www\.)?(?:x|twitter)\.com/(\w+)/status/(\d{15,20})/?(?:\?[^#]*)?", re.I)


def parse_post(url: str, text: str, summary: str = "") -> dict:
    match = POST.fullmatch(url)
    if not match or match[1].lower() not in PEOPLE:
        raise ValueError("Expected a watched author's X post URL")
    handle, post_id = match[1].lower(), match[2]
    # Snowflakes encode the UTC creation time, including for imports without timestamps.
    stamp = datetime.fromtimestamp(((int(post_id) >> 22) + 1288834974657) / 1000, timezone.utc)
    if stamp > datetime.now(timezone.utc):
        raise ValueError("Post timestamp is in the future")
    if not (text.strip() or summary.strip()):
        raise ValueError("Expected post text or a summary")
    return dict(id=post_id, handle=handle, published_at=stamp.isoformat(timespec="seconds"),
                text=text.strip(), summary=summary.strip())


def from_edition(edition: dict):
    for key, group in edition["channels"].items():
        for item in group.get("items", []):
            url = item.get("playable_url" if key == "daily" else "source_url") or ""
            match = POST.fullmatch(url)
            if not match or match[1].lower() not in PEOPLE:
                continue
            # Keep upstream paraphrases separate from direct speech.
            summary = re.sub(r"^【[^】]*】", "", item.get("summary") or "").strip()
            if summary and not summary.startswith("https://"):
                try:
                    post = parse_post(url, "", summary)
                except ValueError:
                    # A bad attribution should not break the daily publication.
                    continue
                if key != "daily" and item.get("author_claim"):
                    post["archive_claim"] = item["author_claim"]
                yield post


def merge(path: Path, incoming, *, source="archive", cursor=None):
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    posts = {post["id"]: post for post in old.get("posts", []) if post["handle"] in PEOPLE}
    for post in incoming:
        existing = posts.get(post["id"])
        if existing and source == "archive" and (existing["text"] or existing.get("archive_claim")):
            continue
        if existing and not post["summary"] and (not existing["text"] or post["text"] == existing["text"]):
            post["summary"] = existing["summary"]
        posts[post["id"]] = post
    result = {**old, "people": PEOPLE, "posts": sorted(posts.values(), key=lambda p: int(p["id"]), reverse=True)[:300]}
    if source != "archive":
        result.update(source=source, checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    if cursor:
        result["since_id"] = cursor
    if old == result:
        return
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as tmp:
        json.dump(result, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
    Path(tmp.name).chmod(0o644)
    os.replace(tmp.name, path)


def sync_api(path: Path, token: str):
    since = json.loads(path.read_text()).get("since_id") if path.exists() else None
    query = " OR ".join("from:" + name for name in PEOPLE)
    params = {"query": f"({query}) -is:retweet", "max_results": 100,
              "expansions": "author_id", "tweet.fields": "note_tweet"}
    if since:
        params["since_id"] = since
    posts = []
    while True:
        req = Request("https://api.x.com/2/tweets/search/recent?" + urlencode(params),
                      headers={"Authorization": "Bearer " + token})
        with urlopen(req, timeout=25) as response:
            page = json.load(response)
        if page.get("errors") or "meta" not in page:
            raise ValueError("X returned an incomplete result")
        users = {u["id"]: u["username"] for u in page.get("includes", {}).get("users", [])}
        for tweet in page.get("data", []):
            handle = users[tweet["author_id"]]
            url = f"https://x.com/{handle}/status/{tweet['id']}"
            posts.append(parse_post(url, tweet.get("note_tweet", {}).get("text") or tweet["text"]))
        more = page["meta"].get("next_token")
        if not more or len(posts) >= 300:
            break
        params["next_token"] = more
    merge(path, posts, source="api", cursor=max((p["id"] for p in posts), key=int, default=since))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input", type=Path, help="Grok Bot JSON array of {url, text, summary?}")
    mode.add_argument("--api", action="store_true")
    parser.add_argument("--interval", type=int, help="Repeat X API checks every N seconds (minimum 60)")
    parser.add_argument("--output", type=Path, default=REPO_ROOT / "data/voices.json")
    args = parser.parse_args()
    if args.interval is not None and (not args.api or args.interval < 60):
        parser.error("--interval requires --api and at least 60 seconds")
    if args.input:
        rows = json.loads(args.input.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            parser.error("Expected an array of posts")
        merge(args.output, [parse_post(**row) for row in rows], source="bot")
        return
    token = os.getenv("X_BEARER_TOKEN")
    if not token:
        parser.error("Set X_BEARER_TOKEN in the collector environment")
    while True:
        try:
            sync_api(args.output, token)
        except (OSError, ValueError, KeyError) as error:
            if not args.interval:
                raise
            print(f"X unavailable ({type(error).__name__}), keeping previous feed", flush=True)
        if not args.interval:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
