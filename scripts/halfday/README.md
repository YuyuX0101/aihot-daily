# aihot halfday scripts

Fixed mechanical steps for the 「aihot 半天更新」 routine. Do **not** rewrite these each run.

## Layout

| File | Role |
|------|------|
| `queries.json` | Fixed builder/deals X query list + FxTwitter account list |
| `git-askpass.sh` | Fixed GitHub askpass (reads `GITHUB_TOKEN` from `/home/box/agent-data/daily-radar/secrets/osr.env`) |
| `prepare_run.py` | Workdir, window, git pull, backups |
| `build_dedup.py` | Published id/url/title dedup set |
| `fetch_official_daily.py` | GET aihot.news API only → daily-from-api feeds |
| `emit_x_plan.py` | Emit fixed X search plan for current window |
| `collect_non_x.py` | HN / V2EX / FxTwitter deal-account timelines |
| `filter_candidates.py` | Merge X dumps + non-x, window+dedup filter → `candidates.json` |
| `append_feeds.py` | Append `selected.json` into today's feeds (never overwrite prior items) |
| `run_build.sh` | `tools.aihot_pipeline run` + unittest (no push) |
| `publish.py` | Selective commit + push with fixed askpass (no `git add .`, no force) |
| `live_verify.py` | Verify **today** page + snapshot + days.json only |
| `write_report.py` | Short result note; verbose only on failure |

## Typical run (Beijing 10:00 / 22:00)

```bash
export AIHOT_HALFDAY_WORKDIR=/workspace/aihot-YYYYMMDD{am|pm}
export AIHOT_REPO=/workspace/aihot-daily-prod
cd "$AIHOT_REPO"

python3 scripts/halfday/prepare_run.py
python3 scripts/halfday/build_dedup.py
# morning: fetch official daily; evening: --skip-if-exists
python3 scripts/halfday/fetch_official_daily.py --skip-if-exists
python3 scripts/halfday/emit_x_plan.py
python3 scripts/halfday/collect_non_x.py
# Model/MCP: run each group in raw/x_search_plan.json via connectors/x searchPostsAll
# (or grok CLI if present). Save dumps as raw/x_<id>.json. Do not invent queries.
python3 scripts/halfday/filter_candidates.py
# Model: read candidates.json, pick items, write selected.json (Chinese title/summary)
python3 scripts/halfday/append_feeds.py
bash scripts/halfday/run_build.sh
python3 scripts/halfday/publish.py          # omit / use --dry-run when testing
python3 scripts/halfday/live_verify.py
python3 scripts/halfday/write_report.py
```

## Rules preserved

- Trust tags: only `aihot_repost` / `unverified_upstream` / `untested` / `hearsay` / `author_claim`
- Forbidden: `verified`, `page_reachable`
- Times: Asia/Shanghai, no bare Z on pages
- Site: https://aihot.travisyy.top
- Append same-day content; do not invent entries
- No Feishu, no DNS, no GitHub Pages CNAME, no force push
