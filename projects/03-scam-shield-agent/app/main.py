"""Scam Shield backend: the tools Ava (ElevenLabs voice agent) calls during an INBOUND call.

Story: a scammer asked for a replacement SIM in Laura's name. TelcoDemo put the swap
on hold and texted Laura. Laura calls TelcoDemo, and Ava stops the fraud in one call.

Agent tools (webhook tools in ElevenLabs, header X-API-Key):
  POST /tools/verify_customer       check name + last 4 digits of the line + birth year
  POST /tools/get_pending_requests  list SIM swap / port-out requests on hold
  POST /tools/block_sim_swap        reject a pending request
  POST /tools/create_fraud_case     open an FR-XXXX case and text the customer
  POST /tools/activate_scam_shield  turn on the Scam Shield subscription

Demo endpoints (for the Loom recording):
  GET  /health                      service check
  GET  /                            live fraud operations console (updates itself every second)
  GET  /api/state                   the console's data as JSON
  POST /demo/reset                  put the demo back to its starting state (button on the console)
"""

from __future__ import annotations

import copy
import json
import logging
import os
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "demo_data.json"
CONSOLE_FILE = Path(__file__).resolve().parent / "static" / "console.html"
HOLD_SECONDS = 30 * 60
API_KEY = os.getenv("TOOLS_API_KEY", "")  # empty = no key required (local testing only)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("scamshield")

app = FastAPI(title="Scam Shield – TelcoDemo agent tools", version="1.0.0")

SEED: dict = json.loads(DATA_FILE.read_text(encoding="utf-8"))
STATE: dict = {}


def reset_state() -> None:
    STATE.clear()
    STATE.update(copy.deepcopy(SEED))
    started = time.time()
    STATE["cases"] = []
    STATE["events"] = []
    STATE["verification"] = {"status": "pending", "attempts": 0, "customer_id": None, "at": None}
    for r in STATE["requests"]:
        r["hold_started"] = started
        r["hold_expires"] = started + HOLD_SECONDS
        r["resolved_at"] = None
    laura = STATE["customers"][0]
    STATE["sms"] = [{"to": f"••{laura['line'][-4:]}", "at": started - 240, "kind": "alert",
                     "text": "TelcoDemo: a SIM replacement was requested for your line at TelcoDemo Unicentro. "
                             "If it wasn't you, call our fraud line *611. We will never ask you for codes."}]


reset_state()


# ---------- helpers ----------

def digits(value: Optional[str]) -> str:
    return re.sub(r"\D", "", value or "")


def simplify(text: Optional[str]) -> str:
    """Lowercase, no accents, single spaces: 'Laura  Gómez' -> 'laura gomez'."""
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return " ".join(text.lower().split())


def now() -> str:
    return datetime.now(timezone.utc).strftime("%H:%M:%S UTC")


def event(text: str, kind: str = "info") -> None:
    STATE["events"].insert(0, {"time": now(), "at": time.time(), "kind": kind, "text": text})
    del STATE["events"][40:]
    log.info(text)


def get_customer(customer_id: str) -> dict:
    for customer in STATE["customers"]:
        if customer["customer_id"] == customer_id:
            return customer
    raise HTTPException(status_code=404, detail="Unknown customer_id")


def require_key(x_api_key: str = Header(default="")) -> None:
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    log.info("%s %s -> %s in %.0f ms", request.method, request.url.path,
             response.status_code, (time.perf_counter() - started) * 1000)
    return response


# ---------- request models ----------

class VerifyRequest(BaseModel):
    full_name: str = Field(..., description="Customer's full name as they said it")
    line_last4: str = Field(..., description="Last 4 digits of the phone line")
    birth_year: str = Field(..., description="Year of birth, 4 digits")


class CustomerRequest(BaseModel):
    customer_id: str


class BlockRequest(BaseModel):
    customer_id: str
    request_id: str


class CaseRequest(BaseModel):
    customer_id: str
    scam_type: Literal["sim_swap", "fake_bank_call", "fake_relative", "fake_prize",
                       "fake_technician", "other"] = "sim_swap"
    risk_level: Literal["high", "medium", "low"] = "high"
    summary: str = Field(..., min_length=5, description="One sentence: what happened")


# ---------- agent tools ----------

@app.get("/health")
def health() -> dict:
    return {"status": "ok", "customers": len(STATE["customers"]), "cases": len(STATE["cases"])}


@app.post("/tools/verify_customer", dependencies=[Depends(require_key)])
def verify_customer(req: VerifyRequest) -> dict:
    last4, year, name = digits(req.line_last4), digits(req.birth_year), simplify(req.full_name)
    for customer in STATE["customers"]:
        if customer["line"].endswith(last4) and len(last4) == 4:
            first_name = simplify(customer["name"]).split()[0]
            if customer["birth_year"] == year and first_name in name:
                STATE["verification"] = {"status": "verified", "attempts": STATE["verification"]["attempts"] + 1,
                                         "customer_id": customer["customer_id"], "at": time.time()}
                event(f"Identity verified: {customer['name']} (line ••{last4})", "verify")
                return {
                    "verified": True,
                    "customer_id": customer["customer_id"],
                    "first_name": customer["name"].split()[0],
                    "has_scam_shield": customer["scam_shield"],
                }
    STATE["verification"] = {**STATE["verification"], "status": "failed",
                             "attempts": STATE["verification"]["attempts"] + 1, "at": time.time()}
    event(f"Verification failed for line ••{last4}", "fail")
    return {"verified": False,
            "message": "The details do not match our records. Ask the customer to check them once."}


@app.post("/tools/get_pending_requests", dependencies=[Depends(require_key)])
def get_pending_requests(req: CustomerRequest) -> dict:
    get_customer(req.customer_id)
    pending = [r for r in STATE["requests"]
               if r["customer_id"] == req.customer_id and r["status"] == "on_hold"]
    if not pending:
        return {"pending": [], "message": "No SIM swap or port-out requests are pending on this line."}
    return {"pending": [{k: r[k] for k in ("request_id", "type", "channel", "location", "requested_at")}
                        for r in pending]}


@app.post("/tools/block_sim_swap", dependencies=[Depends(require_key)])
def block_sim_swap(req: BlockRequest) -> dict:
    for r in STATE["requests"]:
        if r["request_id"].upper() == req.request_id.upper() and r["customer_id"] == req.customer_id:
            if r["status"] != "on_hold":
                return {"blocked": False, "message": f"Request {r['request_id']} is already {r['status']}."}
            r["status"] = "blocked"
            r["resolved_at"] = time.time()
            event(f"SIM swap {r['request_id']} blocked by Ava – {r['location']}", "block")
            return {"blocked": True, "request_id": r["request_id"],
                    "message": "The request was rejected. The customer's current SIM keeps working."}
    return {"blocked": False, "message": "No request with that ID on this customer's line."}


@app.post("/tools/create_fraud_case", dependencies=[Depends(require_key)])
def create_fraud_case(req: CaseRequest) -> dict:
    customer = get_customer(req.customer_id)
    case_id = f"FR-{4801 + len(STATE['cases'])}"
    STATE["cases"].append({"case_id": case_id, "customer": customer["name"], "scam_type": req.scam_type,
                           "risk_level": req.risk_level, "summary": req.summary, "time": now(),
                           "at": time.time()})
    sms = (f"TelcoDemo: we opened fraud case {case_id}. Any SIM change on your line was stopped. "
           "We will never ask you for codes or passwords.")
    STATE["sms"].append({"to": f"••{customer['line'][-4:]}", "text": sms, "at": time.time(), "kind": "case"})
    event(f"Fraud case {case_id} opened ({req.risk_level} risk)", "case")
    event(f"Confirmation SMS sent to ••{customer['line'][-4:]}", "sms")
    return {"case_id": case_id, "sms_sent": True}


@app.post("/tools/activate_scam_shield", dependencies=[Depends(require_key)])
def activate_scam_shield(req: CustomerRequest) -> dict:
    customer = get_customer(req.customer_id)
    if customer["scam_shield"]:
        return {"activated": False, "message": "Scam Shield is already active on this line."}
    customer["scam_shield"] = True
    customer["scam_shield_at"] = time.time()
    event(f"Scam Shield activated for {customer['name']} – first month free", "shield")
    return {"activated": True, "price": "6,900 pesos per month", "first_month_free": True,
            "includes": "scam call alerts, SIM swap lock, priority fraud team"}


# ---------- demo endpoints ----------

@app.post("/demo/reset")
def demo_reset() -> RedirectResponse:
    reset_state()
    event("Demo reset: SIM swap SW-5521 on hold, owner alerted by SMS", "reset")
    return RedirectResponse("/", status_code=303)


@app.get("/api/state")
def api_state() -> dict:
    return {"server_time": time.time(), "customers": STATE["customers"], "requests": STATE["requests"],
            "verification": STATE["verification"], "cases": STATE["cases"], "sms": STATE["sms"],
            "events": STATE["events"]}


@app.get("/")
def console() -> FileResponse:
    return FileResponse(CONSOLE_FILE, media_type="text/html")
