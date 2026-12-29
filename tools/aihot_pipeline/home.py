"""Static navigation and today's two-column reading layout."""

from __future__ import annotations

from html.parser import HTMLParser
from typing import Any

from .ingest import load_edition
from .paths import REPO_ROOT
from .render import daily_headline, date_select, page_shell
from .sanitize import escape_text, validate_url


class LegacyDailyParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[dict[str, str]] = []
        self._item: dict[str, str] | None = None
        self._capture: str | None = None
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if tag == "article" and "item" in classes:
            self._item = {"title": "", "summary": "", "source": "", "href": ""}
            return
        if self._item is None:
            return
        for field, class_name in (("title", "item-title"), ("summary", "item-summary"), ("source", "item-source")):
            if tag == "div" and class_name in classes:
                self._capture = field
                self._parts = []
        if tag == "a" and "item-link" in classes and not self._item["href"]:
            self._item["href"] = attributes.get("href") or ""

    def handle_data(self, data: str) -> None:
        if self._capture:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._item is None:
            return
        if tag == "div" and self._capture:
            self._item[self._capture] = "".join(self._parts).strip()
            self._capture = None
            self._parts = []
        elif tag == "article":
            if self._item["title"]:
                self.items.append(self._item)
            self._item = None
            self._capture = None


def _legacy_items(day: str) -> list[dict[str, str]]:
    parser = LegacyDailyParser()
    parser.feed((REPO_ROOT / f"{day}.html").read_text(encoding="utf-8"))
    return parser.items


def _daily_item_html(item: dict[str, Any], day: str, index: int) -> str:
    link = ""
    href = None
    label = "AIHOT 条目"
    for candidate, candidate_label in ((item.get("playable_url"), "原始来源"), (item.get("source_url"), "AIHOT 条目")):
        try:
            href = validate_url(candidate)
        except Exception:
            href = None
        if href:
            label = candidate_label
            break
    if href:
        link = (
            f'<div class="item-links"><a class="item-link" href="{escape_text(href)}" '
            f'rel="noopener noreferrer" target="_blank">{label}</a></div>'
        )
    summary = (item.get("summary") or item.get("author_claim") or "").removeprefix(
        "【上游报道 · AIHOT 转载 · 未独立核验】"
    ).strip()
    if summary == item.get("title") and summary.startswith(("http://", "https://")):
        summary = "原帖仅含分享链接。"
    return f'''<article class="item daily-reading-item" id="daily-{escape_text(day)}-{index}">
<div class="daily-item-heading"><span class="content-index">{index:02}</span><h3 class="item-title">{escape_text(daily_headline(item))}</h3></div>
<div class="item-meta"><span>{escape_text(item.get("author") or "AIHOT")}</span></div>
<p class="reading-copy">{escape_text(summary)}</p>{link}</article>'''


def _legacy_item_html(item: dict[str, str], day: str, index: int) -> str:
    link = ""
    try:
        href = validate_url(item.get("href"))
    except Exception:
        href = None
    if href:
        link = (
            f'<div class="item-links"><a class="item-link" href="{escape_text(href)}" '
            'rel="noopener noreferrer" target="_blank">AIHOT 条目</a></div>'
        )
    return f'''<article class="item daily-reading-item legacy-item" id="legacy-{escape_text(day)}-{index}">
<div class="daily-item-heading"><span class="content-index">{index:02}</span><h3 class="item-title">{escape_text(item["title"])}</h3></div>
<div class="item-meta"><span>{escape_text(item.get("source"))}</span></div>
<p class="reading-copy">{escape_text(item.get("summary"))}</p>{link}</article>'''


def daily_archive(days: list[str], edition_days: list[str]) -> str:
    dates = sorted(set(days) | set(edition_days), reverse=True)
    edition_set = set(edition_days)
    panels = []
    for index, day in enumerate(dates):
        if day in edition_set:
            edition = load_edition(day)
            bucket = (edition.get("channels") or {}).get("daily") or {}
            items = bucket.get("items") or []
            content = '<div class="article-list">' + "".join(
                _daily_item_html(item, day, item_index) for item_index, item in enumerate(items, 1)
            ) + '</div>'
            count = len(items)
        else:
            legacy_items = _legacy_items(day)
            content = '<div class="article-list">' + "".join(
                _legacy_item_html(item, day, item_index) for item_index, item in enumerate(legacy_items, 1)
            ) + '</div>'
            count = len(legacy_items)
        if not count:
            content = '<p class="empty-state-inline">本期暂无日报记录。</p>'
        hidden = "" if index == 0 else " hidden"
        panels.append(
            f'<section class="date-panel" data-date-panel="{escape_text(day)}"{hidden}>'
            f'<div class="date-panel-meta"><span>{escape_text(day)}</span><span>{count} 条</span></div>'

            f'{content}</section>'
        )
    body = ""
    if dates:
        body += f'<div class="page-toolbar">{date_select(dates, dates[0])}</div>' + "".join(panels)
    else:
        body = '<p class="empty">暂无日报。</p>'
    return page_shell(title="AI 日报", kicker="DAILY", heading="AI 行业动态",
                      lead="AI 行业动态、产品更新与前沿研究。",
                      body=body, active_nav="daily")


def voices_panel(*, compact: bool) -> str:
    if compact:
        return """
<section id="voices" class="rail" aria-labelledby="voice-title">
  <header><h2 id="voice-title" data-icon="x">人物动态</h2><button id="refresh" title="检查更新" aria-label="检查更新" data-icon="refresh"></button><a class="more" href="voices/index.html" data-icon="right">查看全部</a></header>
  <small id="sync-state" role="status"></small>
  <div id="people" aria-label="按人物筛选"></div>
  <div id="posts">正在读取动态…</div>
</section>
<script src="assets/voices.js?v=1" defer></script>"""
    return """
<section id="voices" class="timeline" aria-labelledby="voice-title">
  <header><h2 id="voice-title">动态流</h2><button id="refresh" title="检查更新" aria-label="检查更新" data-icon="refresh"></button></header>
  <small id="sync-state" role="status"></small>
  <div class="timeline-layout">
    <aside class="people-panel" aria-labelledby="people-title"><h3 id="people-title">关注人物</h3><div id="people" aria-label="按人物筛选"></div></aside>
    <div id="posts">正在读取动态…</div>
  </div>
</section>
<script src="../assets/voices.js?v=1" defer></script>"""


def build_voices() -> str:
    return page_shell(title="X 动态 · AI 日报", kicker="X", heading="X 人物动态",
                      lead="关注 AI 领域关键人物，按人物筛选并查看原帖。", active_nav="voices",
                      body=voices_panel(compact=False))


def build_home() -> str:
    tabs, sections = [], []
    for key, icon, title, label in (
        ("daily", "flame", "今日热点", "全部日报"),
        ("builder", "box", "AI Builder", "全部作品"),
        ("deals", "gift", "羊毛雷达", "全部优惠"),
    ):
        tabs.append(f'<button data-channel="{key}" data-icon="{icon}" aria-controls="{key}" '
                    f'aria-pressed="{str(key == "daily").lower()}"><span class="tab-label">{title}</span><small></small></button>')
        hidden = "" if key == "daily" else " hidden"
        sections.append(f"""
<section id="{key}" class="news-section desk-{key}" aria-label="{title}"{hidden}>
  <div class="channel-content" aria-live="polite"><p>正在读取当日内容…</p></div>
  <a class="archive-link" href="{key}/index.html" data-icon="right">{label}</a>
</section>""")
    body = f"""
<section class="cover" aria-labelledby="cover-title">
  <div class="cover-copy">
    <div class="issue-line">
      <time id="business-day" class="issue-date" data-icon="calendar">北京时间</time>
      <div class="date-picker home-date-picker" data-home-calendar>
        <button type="button" class="select-trigger" data-calendar-trigger aria-label="选择期次日期" aria-haspopup="dialog" aria-expanded="false" aria-controls="home-calendar-panel" disabled><span data-calendar-value>最新一期</span></button>
        <div class="home-calendar-panel" id="home-calendar-panel" role="dialog" aria-label="选择期次日期" hidden>
          <header class="home-calendar-header"><button type="button" data-calendar-prev data-icon="right" aria-label="上个月"></button><strong data-calendar-month></strong><button type="button" data-calendar-next data-icon="right" aria-label="下个月"></button></header>
          <div class="home-calendar-weekdays" aria-hidden="true"><span>一</span><span>二</span><span>三</span><span>四</span><span>五</span><span>六</span><span>日</span></div>
          <div class="home-calendar-grid" data-calendar-grid></div>
          <footer class="home-calendar-footer"><button type="button" data-calendar-latest aria-pressed="true">最新一期</button></footer>
        </div>
      </div>
    </div>
    <h1 id="cover-title">今日 <span>AI</span> 速览</h1>
    <div class="stats"></div>
  </div>
</section>
<div id="today" class="reading-flow" aria-label="今日统一期次">
  <div class="left-column">
    <nav class="section-dock" aria-label="切换本期栏目">{''.join(tabs)}
      <button id="density" data-icon="list" title="切换为紧凑视图" aria-label="切换为紧凑视图" aria-pressed="false"></button>
    </nav>
{''.join(sections)}
  </div>
{voices_panel(compact=True)}
</div>
<noscript>请启用 JavaScript 查看首页，或从导航进入各栏目归档。</noscript>
<script src="assets/home-calendar.js?v=3" defer></script>
<script src="assets/today.js?v=17" defer></script>"""
    return page_shell(title="AI 日报 · 今日 AI 速览", kicker="", heading="", lead="", body=body,
                      active_nav="home", css_href="assets/editorial.css", home_href="index.html")
