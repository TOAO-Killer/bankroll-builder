"""Local dashboard. No authentication. Keep it on localhost."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from capital_engine.errors import CapitalError
from capital_engine.offers import apply_stripe_event, verify_stripe_signature
from capital_engine.report import snapshot

_PAGE = Path(__file__).resolve().parent / "static" / "index.html"


def _approval_public(item: dict) -> dict:
    """Compact fields for the UI (no secrets)."""
    meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    likelihood = item.get("likelihood")
    if likelihood is None:
        likelihood = meta.get("likelihood")
    return {
        "id": item.get("id"),
        "type": item.get("type"),
        "status": item.get("status"),
        "summary": item.get("summary") or "",
        "thesis": item.get("thesis") or item.get("rationale") or "",
        "estimated_cost_usd": item.get("estimated_cost_usd"),
        "likelihood": likelihood,
        "risk": item.get("risk") or "",
        "next_step": item.get("next_step") or "",
        "created_at": item.get("created_at"),
    }


def create_app(ctx: object) -> FastAPI:
    app = FastAPI(title="Capital Engine")
    app.state.ctx = ctx

    @app.get("/")
    def index():
        return FileResponse(_PAGE)

    @app.get("/api/snapshot")
    def api_snapshot():
        return snapshot(ctx)

    @app.post("/api/stripe/webhook")
    async def stripe_webhook(request: Request):
        secret = os.environ.get("STRIPE_WEBHOOK_SECRET") or ""
        payload = await request.body()
        try:
            event = verify_stripe_signature(
                payload, request.headers.get("stripe-signature", ""), secret
            )
            result = apply_stripe_event(ctx, event)
        except CapitalError as exc:
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
        return JSONResponse({"ok": True, **result})

    @app.post("/api/kill")
    def api_kill():
        ctx.kill_switch.engage("dashboard")
        ctx.notifier.send(
            "critical",
            "circuit_breaker",
            "Kill switch engaged from the dashboard.",
        )
        return {"ok": True, "kill_switch": True}

    @app.get("/api/user-approvals")
    def api_user_approvals_pending(status: str = "pending"):
        from bankroll.velocity import user_approvals as ua

        items = [_approval_public(x) for x in ua.list_items(status=status)]
        return {
            "ok": True,
            "status": status,
            "count": len(items),
            "items": items,
            "commands": {
                "cli_accept": "python -m bankroll velocity user-approvals accept --id <id>",
                "cli_decline": "python -m bankroll velocity user-approvals decline --id <id>",
                "chat": "Reply in Project chat: accept <id> / decline <id>",
            },
        }

    @app.post("/api/user-approvals/{item_id}/accept")
    def api_user_approvals_accept(item_id: str):
        from bankroll.velocity import user_approvals as ua

        try:
            result = ua.accept(item_id, note="dashboard accept")
        except Exception as exc:
            return JSONResponse(
                {"ok": False, "error": str(exc), "id": item_id},
                status_code=400,
            )
        if not isinstance(result, dict) or not result.get("ok"):
            err = (result or {}).get("error") if isinstance(result, dict) else "accept failed"
            payload = {"ok": False, "error": err, "id": item_id}
            if isinstance(result, dict) and result.get("item"):
                payload["item"] = _approval_public(result["item"])
            return JSONResponse(payload, status_code=400)
        return {
            "ok": True,
            "action": "accepted",
            "item": _approval_public(result.get("item") or {}),
        }

    @app.post("/api/user-approvals/{item_id}/decline")
    def api_user_approvals_decline(item_id: str):
        from bankroll.velocity import user_approvals as ua

        try:
            result = ua.decline(item_id, note="dashboard decline")
        except Exception as exc:
            return JSONResponse(
                {"ok": False, "error": str(exc), "id": item_id},
                status_code=400,
            )
        if not isinstance(result, dict) or not result.get("ok"):
            err = (result or {}).get("error") if isinstance(result, dict) else "decline failed"
            payload = {"ok": False, "error": err, "id": item_id}
            if isinstance(result, dict) and result.get("item"):
                payload["item"] = _approval_public(result["item"])
            return JSONResponse(payload, status_code=400)
        return {
            "ok": True,
            "action": "declined",
            "item": _approval_public(result.get("item") or {}),
        }

    return app
