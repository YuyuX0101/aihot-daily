"""Offline checks for both X ingestion routes and the public timeline."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from tools.aihot_pipeline.voices import PEOPLE, from_edition, merge, parse_post, sync_api

ROOT = Path(__file__).resolve().parents[1]
TIBO = 'https://x.com/thsottiaux/status/1951234567890123456'


class VoicesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.feed = Path(tmp.name) / "voices.json"

    def read(self):
        return json.loads(self.feed.read_text())

    def test_imports_only_watched_status_links(self):
        for bad in (TIBO.replace("x.com", "example.com"), TIBO.replace("thsottiaux", "other"),
                    TIBO + "/extra", TIBO.replace("/status/", "/other/")):
            with self.assertRaises(ValueError):
                parse_post(bad, "text")
        with self.assertRaises(ValueError):
            parse_post(TIBO, "  ")
        post = parse_post(TIBO+"?s=20", "post")
        self.assertEqual(post["id"], "1951234567890123456")
        self.assertTrue(post["published_at"].startswith("2025-08-01"))

    def test_archive_preserves_bot_and_separates_summary(self):
        edition = {"channels": {"daily": {"items": [
            {"playable_url": TIBO, "summary": "【转载】摘要", "author_claim": "转载说明"},
            {"playable_url": "https://example.com/", "summary": "unrelated"},
        ]}}}
        archive = list(from_edition(edition))
        self.assertEqual(len(archive), 1)
        self.assertEqual(archive[0]["summary"], "摘要")
        self.assertFalse(archive[0]["text"])
        merge(self.feed, archive)
        self.assertNotIn("checked_at", self.read())
        post = parse_post(TIBO, "direct", "更新摘要")
        merge(self.feed, [post, post], source="bot")
        before = self.feed.read_bytes()
        merge(self.feed, archive)
        self.assertEqual(self.feed.read_bytes(), before)
        self.assertEqual(self.read()["posts"], [post])
        self.assertEqual(self.read()["source"], "bot")

    @patch("tools.aihot_pipeline.voices.urlopen")
    def test_pagination_cursor_and_failure(self, request):
        def page(post_id, meta):
            return io.BytesIO(json.dumps({
                "includes": {"users": [{"id": "17", "username": "thsottiaux"}]},
                "data": [{"id": post_id, "author_id": "17", "text": "short", "note_tweet": {"text": "full"}}],
                "meta": meta,
            }).encode())
        request.side_effect = [page("1951234567890123456", {"next_token": "next"}),
                               page("1951234567890123455", {}), io.BytesIO(b'{"errors":[{}]}')]
        sync_api(self.feed, "test")
        self.assertEqual(len(self.read()["posts"]), 2)
        self.assertEqual(self.read()["posts"][0]["text"], "full")
        self.assertIn("next_token=next", request.call_args.args[0].full_url)
        previous = self.feed.read_bytes()
        with self.assertRaises(ValueError):
            sync_api(self.feed, "test")
        query = parse_qs(urlsplit(request.call_args.args[0].full_url).query)
        self.assertEqual(query["since_id"], ["1951234567890123456"])
        self.assertIn("from:thsottiaux", query["query"][0])
        self.assertEqual(self.feed.read_bytes(), previous)

    def test_local_profiles_and_timeline(self):
        for handle in PEOPLE:
            self.assertTrue((ROOT / "assets/people" / f"{handle}.webp").is_file())
        feed = json.loads((ROOT / "data/voices.json").read_text())
        self.assertEqual(feed["people"], PEOPLE)
        ids = [int(p["id"]) for p in feed["posts"]]
        self.assertEqual(ids, sorted(set(ids), reverse=True))
        page = (ROOT / "voices/index.html").read_text()
        self.assertIn('id="people"', page)
        self.assertIn('id="sync-state"', page)
        self.assertIn('assets/voices.js', page)
