"""Plugin + runtime patches: auto-scaffold business structure on opportunity events.

Wired via config/plugins.json and bankroll.__main__ install_patches().
"""

from __future__ import annotations

from typing import Any


def handle(event: str, payload: dict | None = None) -> dict | None:
    """bankroll.velocity.plugins contract."""
    payload = dict(payload or {})
    try:
        from bankroll.velocity.business_structure import (
            scaffold_accepted_approval,
            scaffold_from_publish_payload,
            scaffold_business_structure,
            auto_scaffold_enabled,
        )
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"import: {type(exc).__name__}: {exc}"}

    if not auto_scaffold_enabled():
        return {"ok": False, "skipped": True, "reason": "flag off", "event": event}

    ev = (event or "").strip().lower()
    if ev in {"after_offer_publish", "offer_published", "zero_cap_seed"}:
        return scaffold_from_publish_payload(payload)
    if ev in {"ua_accept", "approval_accepted", "after_ua_accept"}:
        item = payload.get("item") if isinstance(payload.get("item"), dict) else payload
        return scaffold_accepted_approval(item)
    if ev in {"scaffold_opportunity", "opportunity_started"}:
        return scaffold_business_structure(payload, trigger=str(payload.get("trigger") or "zero_cap_auto"))
    # Wildcard / unknown: if payload looks like an offer, scaffold
    if payload.get("offer_id") or (payload.get("meta") or {}).get("offer_id"):
        return scaffold_from_publish_payload(payload)
    return {"ok": True, "skipped": True, "reason": f"unhandled event {event}"}


_PATCHED = False


def install_patches() -> dict[str, Any]:
    """Monkeypatch policy coerce + user_approvals.accept for durable auto-scaffold."""
    global _PATCHED
    if _PATCHED:
        return {"ok": True, "already": True}

    from bankroll.velocity import business_structure as bs
    from bankroll.velocity import policy as pol
    from bankroll.velocity import user_approvals as ua

    # Persist flag into configs
    flag = bs.ensure_policy_flag(enabled=True)

    # Extend opportunity defaults / coerce so load_opportunity_policy keeps the flag
    _orig_default = pol._default_opportunity_flags
    _orig_coerce = pol._coerce_opportunity

    def _default_opportunity_flags() -> dict:
        out = dict(_orig_default())
        out["auto_scaffold_business_structure"] = True
        out["paypal_priority"] = False
        return out

    def _coerce_opportunity(raw: Any) -> dict:
        out = dict(_orig_coerce(raw))
        base_flag = True
        if isinstance(raw, dict) and "auto_scaffold_business_structure" in raw:
            base_flag = bool(raw.get("auto_scaffold_business_structure"))
        out["auto_scaffold_business_structure"] = base_flag
        if isinstance(raw, dict) and "paypal_priority" in raw:
            out["paypal_priority"] = bool(raw.get("paypal_priority"))
        else:
            out.setdefault("paypal_priority", False)
        return out

    pol._default_opportunity_flags = _default_opportunity_flags  # type: ignore[attr-defined]
    pol._coerce_opportunity = _coerce_opportunity  # type: ignore[attr-defined]

    # Wrap accept → scaffold immediately
    _orig_accept = ua.accept

    def accept(item_id: str, note: str = "", path=None):  # type: ignore[no-untyped-def]
        result = _orig_accept(item_id, note=note, path=path)
        try:
            if result.get("ok") and isinstance(result.get("item"), dict):
                item = result["item"]
                if str(item.get("status") or "").lower() == "accepted":
                    scaffold = bs.scaffold_accepted_approval(item)
                    result = dict(result)
                    result["business_structure"] = scaffold
        except Exception as exc:  # noqa: BLE001
            result = dict(result)
            result["business_structure_error"] = f"{type(exc).__name__}: {exc}"
        return result

    ua.accept = accept  # type: ignore[assignment]

    # Also wrap decide(accept=True)
    _orig_decide = ua.decide

    def decide(item_id: str, accept: bool = True, note: str = "", path=None):  # type: ignore[no-untyped-def]
        result = _orig_decide(item_id, accept=accept, note=note, path=path)
        try:
            if accept and result.get("ok") and isinstance(result.get("item"), dict):
                item = result["item"]
                if str(item.get("status") or "").lower() == "accepted":
                    scaffold = bs.scaffold_accepted_approval(item)
                    result = dict(result)
                    result["business_structure"] = scaffold
        except Exception as exc:  # noqa: BLE001
            result = dict(result)
            result["business_structure_error"] = f"{type(exc).__name__}: {exc}"
        return result

    ua.decide = decide  # type: ignore[assignment]

    _PATCHED = True
    return {
        "ok": True,
        "patched": ["policy._default_opportunity_flags", "policy._coerce_opportunity", "user_approvals.accept", "user_approvals.decide"],
        "policy_flag": flag.get("auto_scaffold_business_structure"),
    }
