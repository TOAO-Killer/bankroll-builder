"""Open hunt-00 PR via GitHub API (token from .env or git credential; never printed)."""
from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
env_path = ROOT / ".env"
if env_path.is_file():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("GITHUB_TOKEN="):
            raw = line.split("=", 1)[1].strip().strip('"').strip("'")
            os.environ["GITHUB_TOKEN"] = raw
            break

token = (os.environ.get("GITHUB_TOKEN") or "").strip()
if not token:
    try:
        cred = subprocess.check_output(
            ["git", "credential", "fill"],
            input="protocol=https\nhost=github.com\n\n",
            text=True,
            timeout=15,
        )
        for line in cred.splitlines():
            if line.startswith("password="):
                token = line.split("=", 1)[1].strip()
                break
    except Exception:  # noqa: BLE001
        token = ""
if not token:
    raise SystemExit("GITHUB_TOKEN missing")

body = {
    "title": "Zero-cap hunt chase 00:00 America/Denver (2026-11-30)",
    "head": "cursor/zerocap-hunt-00-fe43",
    "base": "main",
    "body": (
        "## Summary\n"
        "- Live hourly zero-cap hunt ~00:00 America/Denver Mon Nov 30.\n"
        "- Honest Stripe/USDC cash poll ($0/$0).\n"
        "- Stack left running: vel 2624 / :8080 14248 / listen 3452 / wd 15160.\n"
        "- Conversion-first redistrib 134 (30 conv + 25 multi + 79 invent); "
        "NEW conversion 0 (band saturated).\n"
        "- Auto-scaffolded 30 live conversion seeds; NEW ua-*=0; 11 PENDING untouched.\n\n"
        "## Test plan\n"
        "- [x] Cash poll via live Stripe balance API\n"
        "- [x] Stack PID + :8080 HTTP 200 verified before/after\n"
        "- [x] Hunt script completed with errors=0\n"
    ),
}
req = urllib.request.Request(
    "https://api.github.com/repos/TOAO-Killer/bankroll-builder/pulls",
    data=json.dumps(body).encode(),
    headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "BankrollBuilderHunt00",
        "Content-Type": "application/json",
    },
    method="POST",
)
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        out = json.loads(resp.read().decode())
except urllib.error.HTTPError as exc:
    print("HTTP", exc.code, exc.read().decode(errors="replace")[:800])
    raise SystemExit(1) from exc
print(out.get("html_url"), "number=", out.get("number"), "state=", out.get("state"))
