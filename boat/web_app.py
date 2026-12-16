from fastapi import FastAPI
from pydantic import BaseModel
from .better_me import BetterMe

app = FastAPI(title="Better Me Employee API")
me = BetterMe()

class JobOffer(BaseModel):
    title: str
    details: str = ""
    kind: str = "job"

class Decision(BaseModel):
    accept: bool

@app.get("/")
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

@app.get("/approvals")
def approvals(status: str | None = None):
    return {"approvals": me.list_approvals(status)}

@app.post("/approvals/{approval_id}/decide")
def decide(approval_id: int, body: Decision):
    updated = me.decide_approval(approval_id, body.accept)
    return {"ok": True, "approval": updated}
