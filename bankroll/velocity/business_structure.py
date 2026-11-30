"""Auto-scaffold full business structure for zero-cap / accepted opportunities.

Trigger: new zero-cap seed auto-start, or chat-accepted ua-*.
Checklist (docs/auto-business-structure.md):
  1) named offer + price
  2) Stripe Payment Link + USDC catalog entry
  3) agent fulfillment path + SLA
  4) distribution channels (landing/desk/outbound/Moltbook draft_on_429)
  5) expand ladder
  6) ops role slots
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DESK = ROOT / "data" / "desk"
STRUCTURE_DIR = DESK / "business_structures"
STRUCTURE_INDEX = DESK / "business_structure_index.json"
OFFERS_CFG = ROOT / "config" / "desk" / "service_offers.json"
OPPORTUNITY_POLICY_PATH = ROOT / "config" / "opportunity_policy.json"
USDC_ADDR_DEFAULT = "0xa38844Df998769d9f9e014186265C99095D19A3B"

OPS_ROLES = ("research", "fulfill", "chase", "settle")
DIST_CHANNELS = ("landing_pages", "desk_board", "outbound_queue", "moltbook")
CONVERSION_MIN = 19.0
CONVERSION_MAX = 79.0


def auto_scaffold_enabled() -> bool:
    """Read durable policy flag (raw JSON — survives coerce stripping)."""
    raw = _read_opportunity_policy_raw()
    if "auto_scaffold_business_structure" in raw:
        return bool(raw.get("auto_scaffold_business_structure"))
    try:
        from bankroll.velocity.policy import load_opportunity_policy

        opp = load_opportunity_policy()
        if isinstance(opp, dict) and "auto_scaffold_business_structure" in opp:
            return bool(opp.get("auto_scaffold_business_structure"))
    except Exception:  # noqa: BLE001
        pass
    return True  # mandate default ON


def _read_opportunity_policy_raw() -> dict[str, Any]:
    if not OPPORTUNITY_POLICY_PATH.is_file():
        return {}
    try:
        data = json.loads(OPPORTUNITY_POLICY_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def ensure_policy_flag(*, enabled: bool = True) -> dict[str, Any]:
    """Persist auto_scaffold_business_structure=true into opportunity_policy + velocity_policy."""
    raw = _read_opportunity_policy_raw()
    raw.setdefault("min_capital_proposal_likelihood_pct", 60.0)
    raw.setdefault("cash_deadline_days", 10.0)
    raw.setdefault("prefer_conversion_over_invent", True)
    raw.setdefault("stop_proposing_below_bar", True)
    raw.setdefault("prefer_zero_cap", True)
    raw.setdefault("conversion_price_band_usd_min", CONVERSION_MIN)
    raw.setdefault("conversion_price_band_usd_max", CONVERSION_MAX)
    raw["auto_scaffold_business_structure"] = bool(enabled)
    raw["rails_primary"] = ["stripe", "usdc"]
    raw["paypal_priority"] = False
    OPPORTUNITY_POLICY_PATH.parent.mkdir(parents=True, exist_ok=True)
    OPPORTUNITY_POLICY_PATH.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")

    try:
        from bankroll.velocity.policy import load_policy, save_policy

        pol = load_policy()
        opp = dict(getattr(pol, "opportunity", None) or raw)
        opp["auto_scaffold_business_structure"] = bool(enabled)
        pol.opportunity = opp
        save_policy(pol)
    except Exception:  # noqa: BLE001
        # velocity_policy.json may still hold opportunity block without the new key
        vp = ROOT / "data" / "learning" / "velocity_policy.json"
        if vp.is_file():
            try:
                doc = json.loads(vp.read_text(encoding="utf-8"))
                if not isinstance(doc, dict):
                    doc = {}
                opp2 = dict(doc.get("opportunity") or {})
                opp2["auto_scaffold_business_structure"] = bool(enabled)
                doc["opportunity"] = opp2
                vp.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
            except (OSError, json.JSONDecodeError):
                pass
    return raw


def _usdc_address() -> str:
    import os

    return (
        (os.environ.get("USDC_RECEIVE_ADDRESS") or "").strip()
        or (os.environ.get("USDC_ADDRESS") or "").strip()
        or USDC_ADDR_DEFAULT
    )


def _default_expand_ladder(offer: dict[str, Any]) -> list[dict[str, Any]]:
    name = str(offer.get("name") or offer.get("title") or "offer")
    price = float(offer.get("amount_usd") or offer.get("price_usd") or 0)
    base = max(price, CONVERSION_MIN)
    return [
        {
            "tier": "entry",
            "name": name,
            "price_usd": round(base, 2),
            "note": "First-cash conversion SKU",
        },
        {
            "tier": "pack",
            "name": f"{name} — weekly pack",
            "price_usd": round(base * 3, 2),
            "note": "Bundle 3 deliverables into a product-line pack",
        },
        {
            "tier": "retainer",
            "name": f"{name} — desk retainer",
            "price_usd": round(max(base * 8, 199), 2),
            "note": "Recurring agent-staffed retainer once first cash books",
        },
    ]


def _default_fulfillment(offer: dict[str, Any]) -> dict[str, Any]:
    turnaround = str(
        offer.get("turnaround")
        or offer.get("sla")
        or "same-day / within 48h after payment clears"
    )
    return {
        "owner": "agent",
        "path": "agent_fulfill",
        "sla": turnaround,
        "deliverable": str(
            offer.get("scope")
            or offer.get("desc")
            or offer.get("name")
            or "Agent-fulfilled digital deliverable"
        ),
        "confirm_cash_before_fulfill": True,
        "rails_required": ["stripe", "usdc"],
    }


def _default_roles() -> list[dict[str, str]]:
    return [
        {"role": "research", "slot": "subagent", "job": "demand + channel fit + expand path"},
        {"role": "fulfill", "slot": "subagent", "job": "deliver scoped work within SLA"},
        {"role": "chase", "slot": "subagent", "job": "outbound + redistrib + buyer follow-up"},
        {"role": "settle", "slot": "subagent", "job": "Stripe poll/webhook + USDC confirm"},
    ]


def _load_index() -> dict[str, Any]:
    if STRUCTURE_INDEX.is_file():
        try:
            data = json.loads(STRUCTURE_INDEX.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {"version": 1, "structures": {}}


def _save_index(index: dict[str, Any]) -> None:
    DESK.mkdir(parents=True, exist_ok=True)
    STRUCTURE_INDEX.write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")


def _ensure_offers_catalog_entry(structure: dict[str, Any]) -> dict[str, Any]:
    """Ensure service_offers.json has named offer + stripe_url + USDC fields."""
    oid = str(structure.get("offer_id") or "")
    if not oid or not OFFERS_CFG.is_file():
        return {"ok": False, "error": "missing offer_id or catalog"}
    cfg = json.loads(OFFERS_CFG.read_text(encoding="utf-8"))
    offers = list(cfg.get("offers") or [])
    by_id = {str(o.get("id")): o for o in offers if isinstance(o, dict)}
    existing = dict(by_id.get(oid) or {})
    price = float(structure.get("price_usd") or existing.get("price_usd") or 0)
    existing.update(
        {
            "id": oid,
            "name": structure.get("offer_name") or existing.get("name") or oid,
            "price_usd": price,
            "turnaround": (structure.get("fulfillment") or {}).get("sla")
            or existing.get("turnaround")
            or "within 48h after payment clears",
            "scope": (structure.get("fulfillment") or {}).get("deliverable")
            or existing.get("scope")
            or f"Agent-fulfilled: {structure.get('offer_name') or oid}",
            "rails": ["stripe", "usdc"],
            "conversion_tier": bool(
                CONVERSION_MIN <= price <= CONVERSION_MAX
                or structure.get("conversion_tier")
            ),
            "business_structure_id": structure.get("structure_id"),
            "auto_scaffolded": True,
        }
    )
    if structure.get("stripe_url"):
        existing["stripe_url"] = structure["stripe_url"]
    usdc = structure.get("usdc") or {}
    if usdc:
        existing["usdc"] = usdc
    by_id[oid] = existing
    cfg["offers"] = list(by_id.values())
    OFFERS_CFG.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "offer_id": oid, "price_usd": price}


def scaffold_business_structure(
    opportunity: dict[str, Any] | None = None,
    *,
    trigger: str = "zero_cap_auto",
    force: bool = False,
    distribute: bool = False,
) -> dict[str, Any]:
    """Ensure full company seed structure for one opportunity / offer.

    Idempotent: re-running updates the structure record without duplicating SKUs.
    Capital/outsource must pass trigger='ua_accept' (after chat accept).
    """
    if not auto_scaffold_enabled() and not force:
        return {"ok": False, "skipped": True, "reason": "auto_scaffold_business_structure=false"}

    opp = dict(opportunity or {})
    offer_id = str(
        opp.get("offer_id")
        or opp.get("id")
        or opp.get("sku_id")
        or ""
    ).strip()
    if not offer_id:
        return {"ok": False, "error": "offer_id required"}

    # Gate: capital/outsource scaffolding only after ua accept
    gate = str(opp.get("gate") or opp.get("approval_type") or "").lower()
    if gate in {"capital", "outsource", "capital_spend"} and trigger != "ua_accept":
        return {
            "ok": False,
            "skipped": True,
            "reason": "capital/outsource gated behind ua-* chat accept",
            "offer_id": offer_id,
        }

    name = str(opp.get("name") or opp.get("title") or offer_id)
    try:
        price = float(opp.get("amount_usd") or opp.get("price_usd") or 0)
    except (TypeError, ValueError):
        price = 0.0
    stripe_url = str(opp.get("stripe_url") or opp.get("url") or "").strip()
    plink_id = opp.get("plink_id") or opp.get("payment_link_id")

    structure_id = f"bs-{offer_id}"
    STRUCTURE_DIR.mkdir(parents=True, exist_ok=True)
    path = STRUCTURE_DIR / f"{structure_id}.json"

    existing: dict[str, Any] = {}
    if path.is_file() and not force:
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = {}

    usdc = {
        "asset": "USDC",
        "amount": price,
        "chains": list(opp.get("chains") or ["base", "ethereum", "polygon"]),
        "receive_address": _usdc_address(),
        "catalog_entry": True,
    }
    if isinstance(opp.get("usdc"), dict):
        usdc.update({k: v for k, v in opp["usdc"].items() if v is not None})

    fulfillment = dict(existing.get("fulfillment") or {})
    fulfillment.update(_default_fulfillment(opp))
    if isinstance(opp.get("fulfillment"), dict):
        fulfillment.update(opp["fulfillment"])

    expand = list(opp.get("expand_ladder") or existing.get("expand_ladder") or _default_expand_ladder(opp))
    roles = list(opp.get("ops_roles") or existing.get("ops_roles") or _default_roles())

    dist_state = {
        "channels": list(DIST_CHANNELS),
        "moltbook_on_429": "draft_file",
        "posted": list((existing.get("distribution") or {}).get("posted") or []),
        "queued": list((existing.get("distribution") or {}).get("queued") or []),
        "last_share": (existing.get("distribution") or {}).get("last_share"),
    }

    now = datetime.now(timezone.utc).isoformat()
    structure: dict[str, Any] = {
        "structure_id": structure_id,
        "offer_id": offer_id,
        "offer_name": name,
        "price_usd": price,
        "conversion_tier": CONVERSION_MIN <= price <= CONVERSION_MAX
        or bool(opp.get("conversion_tier")),
        "zero_cap": bool(opp.get("zero_cap", True)),
        "trigger": trigger,
        "rails": ["stripe", "usdc"],
        "paypal_priority": False,
        "stripe_url": stripe_url or existing.get("stripe_url"),
        "plink_id": plink_id or existing.get("plink_id"),
        "usdc": usdc,
        "fulfillment": fulfillment,
        "distribution": dist_state,
        "expand_ladder": expand,
        "ops_roles": roles,
        "checklist": {
            "offer_named_priced": bool(name and price > 0),
            "stripe_payment_link": bool(
                (stripe_url or existing.get("stripe_url") or "").startswith("https://")
            ),
            "usdc_catalog_entry": True,
            "fulfillment_path_sla": True,
            "distribution_channels": True,
            "expand_ladder": True,
            "ops_role_slots": True,
        },
        "created_at": existing.get("created_at") or now,
        "updated_at": now,
        "source": opp.get("source") or existing.get("source") or "auto_scaffold",
        "lane": opp.get("lane") or existing.get("lane"),
        "sku_kind": opp.get("sku_kind") or existing.get("sku_kind"),
        "approval_id": opp.get("approval_id") or existing.get("approval_id"),
    }

    catalog = _ensure_offers_catalog_entry(structure)
    structure["catalog"] = catalog

    share_result = None
    if distribute and structure.get("stripe_url"):
        try:
            from bankroll.velocity.offer_publisher import publish_offer_channels

            meta = {
                "offer_id": offer_id,
                "settlement": "multi_rail_stripe_usdc",
                "rails": ["stripe", "usdc"],
                "stripe_url": structure["stripe_url"],
                "usdc": usdc,
                "human_share_required": False,
                "conversion_tier": structure["conversion_tier"],
                "business_structure_id": structure_id,
                "auto_scaffolded": True,
            }
            share_result = publish_offer_channels(
                url=str(structure["stripe_url"]),
                title=f"BankrollBuilder — {name} (Stripe+USDC)",
                amount_usd=price,
                meta=meta,
                force_moltbook=True,
            )
            posted = [
                str(c.get("channel"))
                for c in (share_result.get("channels") or [])
                if c.get("ok") or c.get("posted")
            ]
            structure["distribution"]["posted"] = sorted(
                set(structure["distribution"]["posted"]) | set(posted)
            )
            structure["distribution"]["last_share"] = {
                "ts": now,
                "result_ok": bool(share_result.get("ok", True)),
            }
        except Exception as exc:  # noqa: BLE001
            share_result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    path.write_text(json.dumps(structure, indent=2) + "\n", encoding="utf-8")

    index = _load_index()
    structures = dict(index.get("structures") or {})
    structures[offer_id] = {
        "structure_id": structure_id,
        "path": str(path),
        "price_usd": price,
        "trigger": trigger,
        "updated_at": now,
        "checklist_complete": all(structure["checklist"].values()),
    }
    index["structures"] = structures
    index["updated_at"] = now
    index["count"] = len(structures)
    index["auto_scaffold_business_structure"] = True
    _save_index(index)

    complete = all(structure["checklist"].values())
    return {
        "ok": True,
        "structure_id": structure_id,
        "offer_id": offer_id,
        "path": str(path),
        "checklist_complete": complete,
        "checklist": structure["checklist"],
        "catalog": catalog,
        "distribute": share_result,
        "trigger": trigger,
    }


def scaffold_many(
    opportunities: list[dict[str, Any]],
    *,
    trigger: str = "zero_cap_auto",
    distribute: bool = False,
) -> dict[str, Any]:
    rows = []
    for opp in opportunities:
        rows.append(
            scaffold_business_structure(
                opp, trigger=trigger, distribute=distribute
            )
        )
    return {
        "ok": True,
        "count": len(rows),
        "scaffolded": sum(1 for r in rows if r.get("ok")),
        "skipped": sum(1 for r in rows if r.get("skipped")),
        "results": rows,
    }


def scaffold_from_publish_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Hook adapter for after_offer_publish plugin events."""
    meta = dict(payload.get("meta") or {})
    offer = {
        "offer_id": meta.get("offer_id")
        or payload.get("offer_id")
        or meta.get("id"),
        "name": payload.get("title") or meta.get("name") or payload.get("name"),
        "amount_usd": payload.get("amount_usd") or meta.get("amount_usd"),
        "stripe_url": payload.get("url") or meta.get("stripe_url"),
        "plink_id": meta.get("plink_id"),
        "usdc": meta.get("usdc"),
        "conversion_tier": meta.get("conversion_tier"),
        "zero_cap": meta.get("zero_cap", True),
        "lane": meta.get("lane"),
        "sku_kind": meta.get("sku_kind"),
        "source": meta.get("source") or "after_offer_publish",
        "turnaround": meta.get("turnaround"),
        "scope": meta.get("scope") or meta.get("desc"),
    }
    if not offer.get("offer_id"):
        return {"ok": False, "skipped": True, "reason": "no offer_id in publish payload"}
    return scaffold_business_structure(offer, trigger="after_offer_publish")


def scaffold_accepted_approval(item: dict[str, Any]) -> dict[str, Any]:
    """Run scaffold immediately after ua-* chat accept."""
    detail = dict(item.get("detail") or item.get("proposal") or {})
    offer = {
        "offer_id": str(
            detail.get("offer_id")
            or item.get("offer_id")
            or item.get("id")
            or ""
        ),
        "name": detail.get("title") or item.get("title") or detail.get("name"),
        "amount_usd": detail.get("amount_usd") or detail.get("price_usd") or 0,
        "stripe_url": detail.get("stripe_url") or detail.get("url"),
        "zero_cap": bool(detail.get("zero_cap", True)),
        "gate": item.get("gate") or detail.get("gate"),
        "approval_type": item.get("type") or detail.get("type"),
        "approval_id": item.get("id"),
        "conversion_tier": detail.get("conversion_tier"),
        "scope": detail.get("summary") or detail.get("scope") or item.get("summary"),
        "source": "ua_accept",
    }
    # If acceptance is capital/outsource, still scaffold (trigger=ua_accept unlocks gate)
    return scaffold_business_structure(
        offer, trigger="ua_accept", distribute=True
    )
