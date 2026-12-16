#!/usr/bin/env bash
# Selective commit + push of generated site/data files. Never git add . / never force push.
set -euo pipefail
ROOT="${AIHOT_REPO:-/workspace/aihot-daily-prod}"
WD="${AIHOT_HALFDAY_WORKDIR:?AIHOT_HALFDAY_WORKDIR required}"
ASKPASS="${AIHOT_GIT_ASKPASS:-/workspace/aihot-daily-prod/scripts/halfday/git-askpass.sh}"
ED="${1:-}"
if [[ -z "$ED" && -f "$WD/edition_date.txt" ]]; then ED=$(cat "$WD/edition_date.txt"); fi
if [[ -z "$ED" ]]; then echo "edition date required" >&2; exit 2; fi
DRY="${2:-}"
cd "$ROOT"

# Ensure askpass executable
chmod 700 "$ASKPASS" || true

git fetch origin main

# Stage only expected paths (no git add .)
mapfile -t CHANGED < <(git status --porcelain | awk '{print $2}')
TO_ADD=()
for f in "${CHANGED[@]:-}"; do
  [[ -z "$f" ]] && continue
  case "$f" in
    e/"$ED".html|e/index.html|"$ED".html|days.json|version.json| \
    data/editions/"$ED".json|data/editions_index.json|data/home_snapshot.json| \
    data/feeds/"$ED"-builder.json|data/feeds/"$ED"-deals.json|data/feeds/"$ED"-daily-from-api.json| \
    builder/index.html|builder/*|deals/index.html|deals/*|daily/index.html|daily/*|assets/*)
      # reject CNAME and secrets
      [[ "$f" == "CNAME" ]] && continue
      [[ "$f" == *.env ]] && continue
      TO_ADD+=("$f")
      ;;
  esac
done

if [[ ${#TO_ADD[@]} -eq 0 ]]; then
  echo '{"ok":true,"skipped":true,"reason":"nothing_to_commit"}'
  exit 0
fi

printf 'staging %s\n' "${TO_ADD[@]}"
if [[ "$DRY" == "--dry-run" ]]; then
  printf '%s\n' "${TO_ADD[@]}" > "$WD/would_commit_files.txt"
  echo '{"ok":true,"dry_run":true,"files":'"${#TO_ADD[@]}"'}'
  exit 0
fi

git add -- "${TO_ADD[@]}"
MSG="update: ${ED} unified edition"
if [[ -f "$WD/slot.txt" && $(cat "$WD/slot.txt") == evening ]]; then
  MSG="update: ${ED} unified edition (evening append)"
fi
git commit -m "$MSG"

export GIT_ASKPASS="$ASKPASS"
export GIT_TERMINAL_PROMPT=0
# push main (EdgeOne tracks main); never --force
git push origin main
HEAD=$(git rev-parse --short HEAD)
echo "{"ok":true,"commit":"$HEAD","message":"$MSG"}" | tee "$WD/publish_result.json"
