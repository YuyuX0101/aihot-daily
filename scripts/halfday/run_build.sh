#!/usr/bin/env bash
# Build today's unified edition via tools.aihot_pipeline (always dry-run for git/feishu).
set -euo pipefail
ROOT="${AIHOT_REPO:-/workspace/aihot-daily-prod}"
WD="${AIHOT_HALFDAY_WORKDIR:?AIHOT_HALFDAY_WORKDIR required}"
ED="${1:-}"
if [[ -z "$ED" && -f "$WD/edition_date.txt" ]]; then ED=$(cat "$WD/edition_date.txt"); fi
if [[ -z "$ED" ]]; then ED=$(TZ=Asia/Shanghai date +%F); fi
cd "$ROOT"
export AIHOT_SITE_BASE_URL="https://aihot.travisyy.top"
export AIHOT_FEISHU_ENABLED=0
export AIHOT_DRY_RUN=1
export AIHOT_ALLOW_GIT_PUSH=0
export AIHOT_ALLOW_PUSH_MAIN=0
export TZ=Asia/Shanghai

BF="data/feeds/${ED}-builder.json"
DF="data/feeds/${ED}-deals.json"
ARGS=(run --date "$ED" --builder-feed "$BF" --deals-feed "$DF" --write-legacy-html)

# Morning with no prior daily in edition: fetch via HTTP. Evening / daily already present: skip-aihot.
SLOT=$(cat "$WD/slot.txt" 2>/dev/null || echo auto)
if [[ "$SLOT" == "evening" ]] || [[ -f "data/editions/${ED}.json" && "$SLOT" != "morning" ]]; then
  # If edition exists and has daily items, skip re-fetch to avoid churn; else http.
  if python3 -c "import json,sys; d=json.load(open('data/editions/${ED}.json')); sys.exit(0 if (d.get('channels') or {}).get('daily',{}).get('items') else 1)" 2>/dev/null; then
    ARGS+=(--skip-aihot)
  else
    ARGS+=(--http-aihot)
  fi
else
  ARGS+=(--http-aihot)
fi

python3 -m tools.aihot_pipeline "${ARGS[@]}" | tee "$WD/pipeline-run.json"
# unittest subset (fast)
python3 -m unittest discover -s tests -v 2>&1 | tee "$WD/unittest.log" | tail -20
