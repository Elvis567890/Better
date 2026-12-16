import os
import httpx
from fastapi import FastAPI, Request
from pydantic import BaseModel
from .better_me import BetterMe, parse_money_goal
from .world_scout import search_worldwide_opportunities

app = FastAPI(title="Better Me Employee API")
me = BetterMe()

class JobOffer(BaseModel):
    title: str
    details: str = ""
    kind: str = "job"
    worldwide: bool = True

class Decision(BaseModel):
    accept: bool

class TelegramCommand(BaseModel):
    text: str
    chat_id: str | int | None = None

async def _send_telegram(chat_id: str | int | None, text: str):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    target_chat = str(chat_id or os.environ.get("TELEGRAM_CHAT_ID", "")).strip()
    if not token or not target_chat:
        return False
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": target_chat, "text": text[:3900]},
            )
            return r.status_code == 200
    except Exception:
        return False

def _release_worldwide_job(text: str, chat_id: str | int | None = None):
    check = me.evaluate_request(text)
    if not check["allowed"]:
        return {"ok": False, "blocked": True, **check}

    amount, currency = parse_money_goal(text, default_currency=os.environ.get("BETTER_ME_CURRENCY", "USD"))
    goal_id = me.set_income_goal(text, target_amount=amount, currency=currency, worldwide=True)
    leads = search_worldwide_opportunities(text, target_amount=amount, currency=currency, limit=5)

    queued_ids = []
    for lead in leads[:3]:
        aid = me.queue_approval(
            title=f"[Worldwide {amount:g} {currency}] {lead['title']}",
            details=f"url={lead['url']} | notes={lead['notes']} | chat_id={chat_id or ''}",
            kind="worldwide_job",
        )
        queued_ids.append(aid)

    return {
        "ok": True,
        "blocked": False,
        "goal_id": goal_id,
        "target_amount": amount,
        "currency": currency,
        "worldwide": True,
        "leads_found": len(leads),
        "queued_approval_ids": queued_ids,
        "top_leads": leads[:3],
        "message": (
            f"Released worldwide search for goal '{text}' "
            f"(target={amount:g} {currency}). Queued {len(queued_ids)} jobs for boss approval: {queued_ids}"
        ),
    }

@app.get("/")
@app.head("/")
def root():
    return {"ok": True, "service": "better-me", **me.status_summary()}

@app.get("/health")
def health():
    return {"ok": True, "service": "better-me"}

@app.get("/status")
def status():
    return me.status_summary()

@app.post("/jobs/offer")
def offer_job(offer: JobOffer):
    if offer.worldwide:
        return _release_worldwide_job(f"{offer.title} {offer.details}".strip())
    check = me.evaluate_request(f"{offer.title} {offer.details}")
    if not check["allowed"]:
        return {"accepted": False, "blocked": True, **check}
    approval_id = me.queue_approval(offer.title, offer.details, offer.kind)
    return {
        "accepted": False,
        "waiting_for_boss": True,
        "approval_id": approval_id,
        "message": f"Job '{offer.title}' queued (id={approval_id}). Waiting for boss approval.",
        **check,
    }

@app.post("/jobs/telegram")
async def handle_telegram_command(cmd: TelegramCommand):
    res = _release_worldwide_job(cmd.text, chat_id=cmd.chat_id)
    if res.get("blocked"):
        msg = f"BLOCKED: {res.get('reason')}"
    else:
        lines = [res["message"]]
        for item in res.get("top_leads", []):
            lines.append(f"- {item['title']}: {item['url']}")
        msg = "\n".join(lines)
    sent = await _send_telegram(cmd.chat_id, msg)
    return {**res, "telegram_sent": sent}

@app.post("/telegram/webhook")
async def telegram_webhook(request: Request):
    payload = await request.json()
    msg = payload.get("message") or payload.get("edited_message") or {}
    text = (msg.get("text") or "").strip()
    chat_id = (msg.get("chat") or {}).get("id")
    if not text:
        return {"ok": True, "ignored": True}

    if text.startswith("/approve "):
        parts = text.split()
        if len(parts) >= 2 and parts[1].isdigit():
            updated = me.decide_approval(int(parts[1]), True)
            await _send_telegram(chat_id, f"Accepted approval #{parts[1]}: {updated.get('title')}")
            return {"ok": True, "action": "approve", "approval": updated}

    if text.startswith("/decline "):
        parts = text.split()
        if len(parts) >= 2 and parts[1].isdigit():
            updated = me.decide_approval(int(parts[1]), False)
            await _send_telegram(chat_id, f"Declined approval #{parts[1]}: {updated.get('title')}")
            return {"ok": True, "action": "decline", "approval": updated}

    if text == "/status":
        st = me.status_summary()
        await _send_telegram(chat_id, f"Better Me status: {st}")
        return {"ok": True, "action": "status", "status": st}

    res = _release_worldwide_job(text, chat_id=chat_id)
    if res.get("blocked"):
        reply = f"BLOCKED: {res.get('reason')}"
    else:
        reply = res["message"] + "\n" + "\n".join(
            f"• {x['title']} -> {x['url']}" for x in res.get("top_leads", [])
        )
    await _send_telegram(chat_id, reply)
    return {"ok": True, "result": res}

@app.get("/approvals")
def approvals(status: str | None = None):
    return {"approvals": me.list_approvals(status)}

@app.post("/approvals/{approval_id}/decide")
def decide(approval_id: int, body: Decision):
    updated = me.decide_approval(approval_id, body.accept)
    return {"ok": True, "approval": updated}
