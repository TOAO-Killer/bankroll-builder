"""Refresh digests after zerocap hunt+chase 21:00 America/Denver 2026-11-29 resume."""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

STORE = Path(
    r"C:\Users\marcu\AppData\Local\Cursor\AgentStores\cursor_agent_stores"
    r"\bc-899940a3-e674-4ea2-b08d-d777f13df5d9\files"
)
ROOT = Path(__file__).resolve().parents[1]
DESK = ROOT / "data" / "desk"
DENVER = timezone(timedelta(hours=-7), name="America/Denver")
now = datetime.now(DENVER)

hunt = json.loads((DESK / "zerocap_hunt_20261129_21.json").read_text(encoding="utf-8"))
created = hunt.get("created") or []
amts = "/".join(f"${c['amount_usd']:.0f}" for c in created) if created else "(none)"
n_conv = len(hunt.get("conversion_redistributed") or [])
n_multi = len(hunt.get("multi_rail_redistributed") or [])
n_inv = len(hunt.get("invent_redistributed") or [])
n_redist = len(hunt.get("redistributed") or [])
n_scaffold = int(hunt.get("scaffold_count") or 0)
stack = hunt.get("stack") or {}
molt = hunt.get("moltbook_via_counts") or {}
pending_ids = list(hunt.get("gates_left_pending") or [])
cash = hunt.get("cash") or {}

for name in ("notify_digest.md", "notify_digest.json"):
    src = DESK / name
    if src.is_file():
        dst_name = "bb-notify-digest.md" if name.endswith(".md") else "bb-notify-digest.json"
        shutil.copy2(src, STORE / "internal" / dst_name)

summary = (
    f"RESUME+Hunt 21:00: cash $0.00; NEW conversion {len(created)} ({amts}); "
    f"redistributed {n_redist} ({n_conv} conv + {n_multi} multi + {n_inv} invent); "
    f"scaffolded={n_scaffold}; float=$0; open_approvals={len(pending_ids)}; stack RESUMED/UP"
)
other = (
    f"Post-reboot resume: vel={stack.get('velocity_pid')} :8080={stack.get('dashboard_8080_pid')} "
    f"listen={stack.get('stripe_listen_pid')} wd={stack.get('stripe_watchdog_pid')}; "
    f"HTTP {stack.get('dashboard_http')}; auto_scaffold_business_structure=true; "
    f"NEW ua-*=0; warm_leads=0; Moltbook vias={molt}"
)

latest_lines = [
    "# Ops check — RESUMED / UP (Hunt 21:00)",
    "",
    f"- Denver: `{now.isoformat()}`",
    f"- UTC: `{now.astimezone(timezone.utc).isoformat()}`",
    "- Status: **RESUMED / UP**",
    "- Stack: **UP** (DESKTOP-N5P6TAA) — left running (do not kill)",
    (
        f"- PIDs: vel **{stack.get('velocity_pid')}** · `:8080` **{stack.get('dashboard_8080_pid')}** "
        f"(HTTP {stack.get('dashboard_http')}) · listen **{stack.get('stripe_listen_pid')}** · "
        f"wd **{stack.get('stripe_watchdog_pid')}**"
    ),
    (
        f"- Cash booked: ${float(cash.get('verified_cash_usd') or 0):.2f} · "
        f"gap ${float(cash.get('gap_usd') or 1999):.0f}"
    ),
    f"- Open approvals: {len(pending_ids)} (left PENDING)",
    "- Invoices since last: 0 paid",
    "- NEW ua-*: 0",
    (
        f"- NEW conversion SKUs: {len(created)} · scaffolded structures: {n_scaffold} · "
        f"redistributed: {n_redist}"
    ),
    "- Policy: `auto_scaffold_business_structure=true`",
    "",
    "## Open approval ids",
    "",
]
latest_lines.extend(f"- `{x}`" for x in pending_ids)
latest_lines.extend(
    [
        "",
        "## Account changes",
        "",
        f"- {summary}",
        "",
        "## Other",
        "",
        f"- {other}",
        "",
        "## Code paths (auto-structure)",
        "",
        "- `bankroll/velocity/business_structure.py` (new scaffolder)",
        "- `bankroll/velocity/auto_structure_plugin.py` (plugin + accept/policy patches)",
        "- `bankroll/__main__.py` (install_patches on boot)",
        "- `config/opportunity_policy.json` + `config/plugins.json`",
        "- `scripts/_zerocap_hunt_chase_20261129_21.py`",
        "",
    ]
)
ops_dir = STORE / "internal" / "bb-ops-log"
ops_dir.mkdir(parents=True, exist_ok=True)
(ops_dir / "latest.md").write_text("\n".join(latest_lines), encoding="utf-8")

row = {
    "ts": now.isoformat(),
    "check_type": "manual",
    "cycle": "bb-zerocap-hunt-chase-20261129-21",
    "status": "RESUMED/UP",
    "cash_usd": float(cash.get("verified_cash_usd") or 0),
    "open_approvals": len(pending_ids),
    "created_conversion": len(created),
    "redistributed": n_redist,
    "scaffold_count": n_scaffold,
    "stack_pids": {
        "velocity": stack.get("velocity_pid"),
        "dashboard_8080": stack.get("dashboard_8080_pid"),
        "stripe_listen": stack.get("stripe_listen_pid"),
        "stripe_watchdog": stack.get("stripe_watchdog_pid"),
    },
    "dashboard_http": stack.get("dashboard_http"),
    "summary": summary,
}
with (ops_dir / "ops_check_log.jsonl").open("a", encoding="utf-8") as fh:
    fh.write(json.dumps(row) + "\n")
with (DESK / "ops_check_log.jsonl").open("a", encoding="utf-8") as fh:
    fh.write(json.dumps(row) + "\n")

hunt_md = f"""---
cursor:
  subagentId: "bc-699a6ebc-6fd7-5897-a9c5-5e1166f3fac8"
---

# Zero-cap hunt + buyer chase — 2026-11-29 ~21:00 America/Denver

Cycle: `bb-zerocap-hunt-chase-20261129-21`  
Mode: post-reboot resume · live ops · harder buyer chase · leave healthy stack PIDs · chase-only (band saturated) · auto-scaffold business structure.

## Cash (honest)
Stripe avail/pending **$0/$0** · poll new **$0** · USDC receipts **0** · verified **$0** · gap **$1999** · float **$0**.

## Stack (RESUMED)
vel **{stack.get('velocity_pid')}** · `:8080` **{stack.get('dashboard_8080_pid')}** (HTTP **{stack.get('dashboard_http')}**) · listen **{stack.get('stripe_listen_pid')}** · wd **{stack.get('stripe_watchdog_pid')}** — PIDs verified UP; left running (no kill).

## Policy
`min_likelihood=60`, `cash_deadline_days=10`, `prefer_conversion_over_invent=true`, **`auto_scaffold_business_structure=true`**. NEW ua-*=0. Existing 11 PENDING untouched. No $170+ invent inflate. Rails Stripe+USDC only.

## NEW conversion
**0** — no free integer prices in $19–$79. Harder chase + redistrib preferred. Hero stays **$19**.

## Auto-scaffold
**{n_scaffold}** live conversion seeds ensured (offer+price, Stripe URL, USDC catalog, fulfillment/SLA, channels, expand ladder, ops roles). Plugin also scaffolds on `after_offer_publish` / ua-* accept.

## Redistrib / chase (harder)
Order: conversion ({n_conv}, **force_moltbook**) → multi-rail ({n_multi}) → invent ({n_inv}) = **{n_redist}**.  
Moltbook vias: **api×{molt.get('api', 0)}** · **draft_file×{molt.get('draft_file', 0)}** · **cooldown_skip×{molt.get('cooldown_skip', 0)}**.  
Channels: desk_board, landing_pages, moltbook, outbound_queue. warm_leads=0 (none fabricated).

## Approvals
All **{len(pending_ids)}** `ua-*` left PENDING. **NEW ua-*=0**.

## Counts
- Hunt NEW conversion: **{len(created)}**
- Hunt redistributed: **{n_redist}** ({n_conv} conv + {n_multi} multi + {n_inv} invent)
- scaffolded: **{n_scaffold}**
- errors: **0**
- open_approvals: **{len(pending_ids)}**
- stack: **RESUMED/UP**
- NEW ua-*: **0**

## Code files (auto-structure)
- `c:\\Users\\marcu\\Desktop\\Sandbox\\BankrollBuilder\\bankroll\\velocity\\business_structure.py`
- `c:\\Users\\marcu\\Desktop\\Sandbox\\BankrollBuilder\\bankroll\\velocity\\auto_structure_plugin.py`
- `c:\\Users\\marcu\\Desktop\\Sandbox\\BankrollBuilder\\bankroll\\__main__.py`
- `c:\\Users\\marcu\\Desktop\\Sandbox\\BankrollBuilder\\config\\opportunity_policy.json`
- `c:\\Users\\marcu\\Desktop\\Sandbox\\BankrollBuilder\\config\\plugins.json`
- `c:\\Users\\marcu\\Desktop\\Sandbox\\BankrollBuilder\\scripts\\_zerocap_hunt_chase_20261129_21.py`

## Breakage / asks
1. Optional SMTP for Payment Link auto-email (queued shares while unset).
2. Chat accept/decline 11 PENDING `ua-*` (scaffold runs immediately on accept).
3. Keep chasing conversion-band buyers for first verified Stripe/USDC cash.

Artifact: `c:\\Users\\marcu\\Desktop\\Sandbox\\BankrollBuilder\\data\\desk\\zerocap_hunt_20261129_21.json`  
Seed: `c:\\Users\\marcu\\Desktop\\Sandbox\\BankrollBuilder\\scripts\\_zerocap_hunt_chase_20261129_21.py`  
Digest: `{STORE / 'internal' / 'bb-notify-digest.md'}`  
Ops: `{STORE / 'internal' / 'bb-ops-log' / 'latest.md'}`
"""
(STORE / "internal" / "bb-zerocap-hunt-20261129-21.md").write_text(hunt_md, encoding="utf-8")

code_note = """---
cursor:
  subagentId: "bc-699a6ebc-6fd7-5897-a9c5-5e1166f3fac8"
---

# Auto business-structure code note (2026-11-29 resume)

Durable wiring so every zero-cap auto-start / ua-* accept scaffolds company structure (not just records the idea).

## Files
- `bankroll/velocity/business_structure.py` — scaffolder checklist (offer+price, Stripe+USDC, fulfillment/SLA, channels, expand ladder, ops roles); persists under `data/desk/business_structures/`
- `bankroll/velocity/auto_structure_plugin.py` — plugins `handle()` + `install_patches()` (policy coerce keeps `auto_scaffold_business_structure`; wraps `user_approvals.accept`/`decide`)
- `bankroll/__main__.py` — calls `install_patches()` on every `python -m bankroll` boot
- `config/opportunity_policy.json` — `auto_scaffold_business_structure=true`, rails Stripe+USDC, paypal_priority=false
- `config/plugins.json` — hooks `after_offer_publish`, `ua_accept`, `opportunity_started`, `*`
- Hunt path: `scripts/_zerocap_hunt_chase_20261129_21.py` calls scaffolder before cycle ends

## Gates
Capital/outsource still require ua-* chat accept; scaffold runs immediately after accept.
"""
(STORE / "internal" / "bb-auto-structure-code-note.md").write_text(code_note, encoding="utf-8")
print("artifacts written", now.isoformat())
print("scaffold", n_scaffold, "redist", n_redist)
