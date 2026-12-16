import json
import os
import httpx
from fastapi import FastAPI, Request
from pydantic import BaseModel
from .better_me import BetterMe
from .goal_engine import discover_requirements, explore_open_web, parse_goal_brief

app = FastAPI(title="Better Me Employee API")
me = BetterMe()

class JobOffer(BaseModel):
    title: str
    details: str = ""
    kind: str = "goal"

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

def _pursue_goal(goal_text: str, chat_id: str | int | None = None):
    check = me.evaluate_request(goal_text)
    if not check["allowed"]:
        return {"ok": False, "blocked": True, **check}

    brief = parse_goal_brief(
        goal_text,
        default_currency=os.environ.get("BETTER_ME_CURRENCY", "USD"),
    )
    findings = explore_open_web(brief, limit=5)
    questions = discover_requirements(brief, findings)

    run_id = me.record_goal_run(
        goal_text=brief["goal"],
        mode=brief["mode"],
        target_amount=brief["target_amount"],
        currency=brief["currency"],
        timeframe=brief["timeframe"],
        questions_json=json.dumps(questions),
        findings_json=json.dumps(findings),
    )

    approval_id = me.queue_approval(
        title=f"Goal #{run_id}: {brief['goal']}",
        details=f"timeframe={brief['timeframe']} | target={brief['target_amount']:g} {brief['currency']} | chat_id={chat_id or ''}",
        kind="goal_execution",
    )

    return {
        "ok": True,
        "blocked": False,
        "run_id": run_id,
        "approval_id": approval_id,
        "brief": brief,
        "research_findings": findings,
        "what_i_need_from_you": questions,
    }

def _format_goal_reply(res: dict) -> str:
    if res.get("blocked"):
        return f"Blocked by safety rule: {res.get('reason')}"
    brief = res["brief"]
    lines = [
        f"Goal #{res['run_id']} started ({brief['timeframe']}): {brief['goal']}",
    ]
    if brief["target_amount"] > 0:
        lines.append(f"Target: {brief['target_amount']:g} {brief['currency']}")
    lines.append(f"Approval needed to execute: #{res['approval_id']}")
    lines.append("Initial open research:")
    for item in res.get("research_findings", [])[:3]:
        lines.append(f"- {item['title']} ({item['url']})")
    lines.append("What I need from you to move forward:")
    for q in res.get("what_i_need_from_you", []):
        lines.append(f"? {q}")
    return "\n".join(lines)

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
    combined = f"{offer.title} {offer.details}".strip()
    return _pursue_goal(combined)

@app.post("/jobs/telegram")
async def handle_telegram_command(cmd: TelegramCommand):
    res = _pursue_goal(cmd.text, chat_id=cmd.chat_id)
    reply = _format_goal_reply(res)
    sent = await _send_telegram(cmd.chat_id, reply)
    return {**res, "telegram_sent": sent, "reply_text": reply}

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
            await _send_telegram(chat_id, f"Approved #{parts[1]}: {updated.get('title')}")
            return {"ok": True, "action": "approve", "approval": updated}

    if text.startswith("/decline "):
        parts = text.split()
        if len(parts) >= 2 and parts[1].isdigit():
            updated = me.decide_approval(int(parts[1]), False)
            await _send_telegram(chat_id, f"Declined #{parts[1]}: {updated.get('title')}")
            return {"ok": True, "action": "decline", "approval": updated}

    if text == "/status":
        st = me.status_summary()
        await _send_telegram(chat_id, f"Status: {json.dumps(st)[:1500]}")
        return {"ok": True, "action": "status", "status": st}

    res = _pursue_goal(text, chat_id=chat_id)
    reply = _format_goal_reply(res)
    await _send_telegram(chat_id, reply)
    return {"ok": True, "result": res}

@app.get("/approvals")
def approvals(status: str | None = None):
    return {"approvals": me.list_approvals(status)}

@app.post("/approvals/{approval_id}/decide")
def decide(approval_id: int, body: Decision):
    updated = me.decide_approval(approval_id, body.accept)
    return {"ok": True, "approval": updated}
