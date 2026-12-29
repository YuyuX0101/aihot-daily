"""Lightweight accessibility / editorial regressions (no browser driver required)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


class EditorialA11yTests(unittest.TestCase):
    def test_home_has_skip_and_nav(self):
        html = (REPO / "index.html").read_text(encoding="utf-8")
        self.assertIn('class="skip-link"', html)
        self.assertIn('aria-label="主导航"', html)
        self.assertIn("assets/editorial.css", html)
        self.assertNotIn('href="e/index.html"', html)
        self.assertIn("data-home-calendar", html)
        self.assertIn("home-calendar.js", html)
        self.assertNotIn("data-preview-picker", html)
        self.assertIn('id="today"', html)
        self.assertIn("今日统一期次", html)
        self.assertIn('class="section-dock"', html)
        self.assertNotIn(">菜单<", html)
        self.assertIn("data/home_snapshot.json", html)
        self.assertIn("AI 日报", html)
        self.assertNotIn("site-footer", html)
        self.assertNotIn("网站预览", html)
        self.assertNotIn("功能预览", html)
        self.assertIn('class="reading-flow"', html)
        self.assertIn('class="left-column"', html)
        self.assertNotIn('class="pager"', html)
        self.assertNotIn("上一页", html)
        self.assertIn('id="voices"', html)
        self.assertIn('href="voices/index.html"', html)
        self.assertIn('assets/voices.js', html)
        self.assertIn('id="cover-title"', html)
        self.assertNotRegex(html, r"(?<!不代表)生产已迁移")

    def test_home_renders_every_entry_and_dynamic_date(self):
        script = (REPO / "assets" / "today.js").read_text(encoding="utf-8")
        self.assertIn("for (const entry of entries)", script)
        self.assertNotIn("entries.slice", script)
        self.assertNotIn("pageSize", script)
        self.assertIn("Asia/Shanghai", script)
        self.assertIn("business-day", script)
        self.assertIn("sourceHref", script)
        self.assertIn("entry-source", script)
        self.assertIn("requestCache", script)
        self.assertIn("queuePrefetch", script)
        self.assertIn('aria-busy', script)
        self.assertNotIn("meta: 'AIHOT 转载 · 未独立核验'", script)
        css = (REPO / "assets" / "editorial.css").read_text(encoding="utf-8")
        self.assertIn("grid-template-columns:minmax(0,1.9fr)", css)
        self.assertNotIn("width:100vw", css)
        self.assertNotIn("webkit-line-clamp", css)
        calendar_script = (REPO / "assets" / "home-calendar.js").read_text(encoding="utf-8")
        self.assertIn("data-calendar-grid", calendar_script)
        self.assertIn("ArrowUp", calendar_script)
        self.assertIn("available.has(date)", calendar_script)
        self.assertIn("return [year, month - 1]", calendar_script)
        self.assertIn("innerWidth - width - 12", calendar_script)
        self.assertIn('.home .cover:has(.select-trigger[aria-expanded="true"])', css)

    def test_channel_pages_show_latest_content_with_lightweight_date_picker(self):
        expectations = {
            "daily": "2026-11-26",
            "builder": "2026-11-22",
            "deals": "2026-11-22",
        }
        for channel, latest in expectations.items():
            html = (REPO / channel / "index.html").read_text(encoding="utf-8")
            self.assertIn("data-date-picker", html)
            self.assertIn(f'data-date-panel="{latest}"', html)
            self.assertIn("date-picker.js", html)
            self.assertNotIn("archive-grid", html)
            self.assertNotIn("list-card", html)
        builder = (REPO / "builder" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Prompt Puncher", builder)
        self.assertNotIn("【速报转载 · 未独立核验 · 未实测】", builder)
        self.assertIn("<h3>SwiftWin Studio</h3>", builder)
        self.assertIn("MCP 接口", builder)
        self.assertIn('class="project-grid"', builder)
        self.assertIn('class="project-topline"', builder)
        self.assertIn('class="project-author"', builder)
        self.assertIn('data-icon="x"', builder)
        self.assertIn('class="project-time"', builder)
        self.assertIn("互动游戏", builder)
        self.assertNotIn("查看来源说明", builder)
        self.assertNotIn("<span>日期</span>", builder)
        daily = (REPO / "daily" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Character.AI", daily)
        self.assertIn("daily-reading-item", daily)
        self.assertIn("daily-item-heading", daily)
        self.assertNotIn('class="claim-box"', daily)
        self.assertIn("content-index", daily)
        self.assertNotIn("内容为 AIHOT 转载", daily)
        self.assertIn("原始来源", daily)
        self.assertNotIn("<h1>AI 日报</h1>", daily)
        self.assertIn("https://mp.weixin.qq.com", daily)
        self.assertIn('class="inner-heading"', daily)
        deals = (REPO / "deals" / "index.html").read_text(encoding="utf-8")
        self.assertIn('class="item deal-item"', deals)
        self.assertNotIn("verification-details", deals)
        self.assertNotIn("作者声明与核验记录", deals)
        self.assertIn("data-current-count", deals)
        self.assertNotIn("核查 2026-", deals)
        voices = (REPO / "voices" / "index.html").read_text(encoding="utf-8")
        self.assertIn('class="timeline-layout"', voices)
        self.assertIn('class="people-panel"', voices)
        picker_script = (REPO / "assets" / "date-picker.js").read_text(encoding="utf-8")
        self.assertIn("enhanceSelect", picker_script)
        self.assertIn("Escape", picker_script)
        self.assertIn("currentPanel", picker_script)
        css = (REPO / "assets" / "editorial.css").read_text(encoding="utf-8")
        self.assertIn('.page-deals .article-list {display:grid;grid-template-columns:repeat(2,minmax(0,1fr))', css)
        self.assertIn(".select-menu", css)
        self.assertIn(".select-trigger:focus-visible", css)
        self.assertIn("url(signal.webp)", css)
        self.assertNotIn(".desk-builder .entry-copy { height:100%", css)

    def test_home_snapshot_matches_latest_real_edition(self):
        import json

        dates = json.loads((REPO / "data" / "editions_index.json").read_text(encoding="utf-8"))
        latest = dates[0]
        edition = json.loads((REPO / "data" / "editions" / f"{latest}.json").read_text(encoding="utf-8"))
        snap = json.loads((REPO / "data" / "home_snapshot.json").read_text(encoding="utf-8"))
        self.assertEqual(snap["edition_date"], latest)
        for channel in ("daily", "builder", "deals"):
            expected = len(edition["channels"][channel].get("items") or [])
            self.assertEqual(snap["counts"][channel], expected)
        self.assertEqual(snap.get("daily_source_date"), latest)
        self.assertTrue(
            (snap.get("daily_official_page") or "").startswith("https://aihot.news/daily/")
        )
        self.assertEqual(len(snap["builder_items"]), snap["counts"]["builder"])
        for item in snap["builder_items"]:
            self.assertTrue(item.get("source_url", "").startswith("https://"))
            self.assertIn("北京时间", item.get("published_beijing") or "")
        self.assertIn("不等于全网无优惠", snap["deals_empty_message"])

    def test_edition_archive_is_removed(self):
        self.assertFalse((REPO / "e" / "index.html").exists())
        self.assertFalse((REPO / "e" / "2026-11-22.html").exists())
        for path in (REPO / "index.html", REPO / "daily" / "index.html", REPO / "builder" / "index.html"):
            self.assertNotIn('href="e/index.html"', path.read_text(encoding="utf-8"))
        self.assertNotIn('href="../e/index.html"', (REPO / "voices" / "index.html").read_text(encoding="utf-8"))
        css = (REPO / "assets" / "editorial.css").read_text(encoding="utf-8")
        self.assertIn(":focus-visible", css)
        self.assertIn("--ink:", css)
        self.assertIn("--paper:", css)

    def test_legacy_overlay_injected_without_wiping_body_copy(self):
        sample = (REPO / "2026-11-20.html").read_text(encoding="utf-8")
        self.assertIn("assets/legacy-daily-overlay.css", sample)
        self.assertIn("AI 日报", sample)
        self.assertIn("assets/date-picker.js", sample)
        self.assertNotIn("user-scalable=no", sample)
        self.assertNotIn("fonts.googleapis.com", sample)
        overlay = (REPO / "assets" / "legacy-daily-overlay.css").read_text(encoding="utf-8")
        self.assertIn(".footer,footer { display:none !important; }", overlay)
        self.assertIn(".top5-section { display:none !important; }", overlay)
        # original inline content markers remain
        self.assertIn("item-summary", sample)

    def test_contrast_rough_check_ink_on_paper(self):
        css = (REPO / "assets" / "editorial.css").read_text(encoding="utf-8")
        ink = re.search(r"--ink:\s*(#[0-9a-fA-F]{6})", css).group(1)
        paper = re.search(r"--paper:\s*(#[0-9a-fA-F]{6})", css).group(1)

        def lum(h: str) -> float:
            r, g, b = (int(h[i : i + 2], 16) / 255 for i in (1, 3, 5))

            def f(c: float) -> float:
                return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

            R, G, B = f(r), f(g), f(b)
            return 0.2126 * R + 0.7152 * G + 0.0722 * B

        ratio = (lum(paper) + 0.05) / (lum(ink) + 0.05)
        if lum(ink) > lum(paper):
            ratio = (lum(ink) + 0.05) / (lum(paper) + 0.05)
        self.assertGreaterEqual(ratio, 7.0, f"contrast {ratio:.2f} for {ink} on {paper}")


if __name__ == "__main__":
    unittest.main()
