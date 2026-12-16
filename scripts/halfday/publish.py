#!/usr/bin/env python3
"""Selective commit + push. Never git add . / never force push. Uses fixed askpass."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_common import ASKPASS, REPO, workdir_from_env  # noqa: E402


ALLOWED_PREFIXES = (
    "e/",
    "data/editions/",
    "data/feeds/",
    "data/editions_index.json",
    "data/home_snapshot.json",
    "days.json",
    "version.json",
    "builder/",
    "deals/",
    "daily/",
    "assets/",
)


def git(args: list[str], check: bool = True, env: dict | None = None) -> subprocess.CompletedProcess:
    e = {**os.environ, **(env or {})}
    return subprocess.run(
        ["git", "-C", str(REPO), *args],
        capture_output=True,
        text=True,
        check=check,
        env=e,
    )


def allowed(path: str, ed: str) -> bool:
    if path in {"CNAME", ".env"} or path.endswith(".env"):
        return False
    if path == f"{ed}.html":
        return True
    if path.startswith("data/feeds/") and ed in path:
        return True
    if path.startswith("data/editions/") and (path.endswith(f"{ed}.json") or path.endswith("editions_index.json")):
        return True
    if path == "data/editions_index.json" or path == "data/home_snapshot.json":
        return True
    if path in {"days.json", "version.json"}:
        return True
    if path.startswith(("builder/", "deals/", "daily/", "assets/")):
        return True
    if path.startswith("e/") and (path.endswith(f"{ed}.html") or path.endswith("index.html") or True):
        # pipeline may refresh date dropdowns on many e/*.html — allow e/ changes
        return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--edition-date", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    w = workdir_from_env()
    ed = args.edition_date or (w / "edition_date.txt").read_text().strip()
    slot = (w / "slot.txt").read_text().strip() if (w / "slot.txt").exists() else ""

    git(["fetch", "origin", "main"], check=False)
    status = git(["status", "--porcelain"], check=False)
    files = []
    for line in (status.stdout or "").splitlines():
        if not line.strip():
            continue
        # handle rename and untracked
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if allowed(path, ed):
            files.append(path)

    if not files:
        print(json.dumps({"ok": True, "skipped": True, "reason": "nothing_to_commit"}))
        return 0

    (w / "would_commit_files.txt").write_text('\n'.join(files) + '\n', encoding="utf-8")
    if args.dry_run:
        print(json.dumps({"ok": True, "dry_run": True, "files": files}, ensure_ascii=False))
        return 0

    git(["add", "--", *files])
    msg = f"update: {ed} unified edition"
    if slot == "evening":
        msg = f"update: {ed} unified edition (evening append)"
    commit = git(["commit", "-m", msg], check=False)
    out = (commit.stdout or "") + (commit.stderr or "")
    if commit.returncode != 0 and "nothing to commit" not in out.lower():
        print(json.dumps({"ok": False, "reason": "commit_failed", "stderr": out[:500]}))
        return 1

    env = {
        "GIT_ASKPASS": str(ASKPASS),
        "GIT_TERMINAL_PROMPT": "0",
        "SSH_ASKPASS": str(ASKPASS),
        "SSH_ASKPASS_REQUIRE": "force",
    }
    os.chmod(ASKPASS, 0o700)
    push = git(["push", "origin", "main"], check=False, env=env)
    if push.returncode != 0:
        print(json.dumps({"ok": False, "reason": "push_failed", "stderr": (push.stderr or "")[:500]}))
        return 1
    head = git(["rev-parse", "--short", "HEAD"], check=False).stdout.strip()
    result = {"ok": True, "commit": head, "message": msg, "files": files}
    (w / "publish_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
