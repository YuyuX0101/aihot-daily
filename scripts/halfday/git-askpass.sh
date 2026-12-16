#!/bin/sh
# Fixed askpass for aihot-daily halfday publish. Token only from osr.env; never echo elsewhere.
case "$1" in
  *Username*) echo "x-access-token" ;;
  *Password*)
    python3 - << 'PY'
from pathlib import Path
for line in Path("/home/box/agent-data/daily-radar/secrets/osr.env").read_text().splitlines():
    if line.startswith("GITHUB_TOKEN="):
        print(line.split("=", 1)[1].strip().strip('"').strip("'"))
        break
PY
    ;;
esac
