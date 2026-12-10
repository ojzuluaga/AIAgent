"""TelcoDemo backend: tools that the ElevenLabs voice agent calls during a phone call.

Endpoints the agent uses (configured as webhook tools in ElevenLabs):
  POST /tools/lookup_customer    find a customer by ID document or phone line
  POST /tools/create_ticket      open a fault ticket
  POST /tools/ticket_status      read a ticket's status

Endpoints for the demo itself:
  GET  /health                   service check
  GET  /tickets                  every ticket opened since the service started
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "customers.json"
API_KEY = os.getenv("TOOLS_API_KEY", "")  # empty = no key required (local testing only)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("telcodemo")

app = FastAPI(title="TelcoDemo voice agent tools", version="1.0.0")

CUSTOMERS: list[dict] = json.loads(DATA_FILE.read_text(encoding="utf-8"))
TICKETS: dict[str, dict] = {}


# ---------- helpers ----------

def digits(value: Optional[str]) -> str:
    """Keep only digits, so '300 111 2233' and '300-111-2233' both match."""
    return re.sub(r"\D", "", value or "")


def find_customer(document_id: Optional[str], line: Optional[str]) -> Optional[dict]:
    doc, ln = digits(document_id), digits(line)
    if ln.startswith("57") and len(ln) == 12:  # +57 country code
        ln = ln[2:]
    for customer in CUSTOMERS:
        if (doc and customer["document_id"] == doc) or (ln and customer["line"] == ln):
            return customer
    return None


def pesos(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + " pesos"


def require_key(x_api_key: str = Header(default="")) -> None:
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - started) * 1000
    log.info("%s %s -> %s in %.0f ms", request.method, request.url.path, response.status_code, elapsed_ms)
    return response


# ---------- request models ----------

class LookupRequest(BaseModel):
    document_id: Optional[str] = Field(None, description="Customer ID document (cédula)")
    line: Optional[str] = Field(None, description="Customer phone line, 10 digits")


class TicketRequest(BaseModel):
    document_id: Optional[str] = None
    line: Optional[str] = None
    issue_type: Literal["sin_senal", "internet_lento", "facturacion", "otro"] = "otro"
    description: str = Field(..., min_length=3, description="What the customer reported, in their words")


class TicketStatusRequest(BaseModel):
    ticket_id: str


# ---------- tools ----------

@app.get("/health")
def health() -> dict:
    return {"status": "ok", "customers": len(CUSTOMERS), "tickets": len(TICKETS)}


@app.post("/tools/lookup_customer", dependencies=[Depends(require_key)])
def lookup_customer(req: LookupRequest) -> dict:
    customer = find_customer(req.document_id, req.line)
    if not customer:
        return {"found": False, "message": "No encontré un cliente con ese documento o línea."}

    parts = [f"Cliente {customer['name']}, {customer['plan']}."]
    if customer["status"] == "suspended":
        parts.append("El servicio está suspendido por falta de pago.")
    if customer["balance_cop"] > 0:
        due = customer["due_date"] or "sin fecha"
        parts.append(f"Saldo pendiente: {pesos(customer['balance_cop'])}, fecha límite {due}.")
    else:
        parts.append("No tiene saldo pendiente.")
    if customer["data_left_gb"] is not None:
        parts.append(f"Le quedan {customer['data_left_gb']} GB de datos.")

    return {
        "found": True,
        "name": customer["name"],
        "plan": customer["plan"],
        "status": customer["status"],
        "balance_cop": customer["balance_cop"],
        "data_left_gb": customer["data_left_gb"],
        "due_date": customer["due_date"],
        "summary_for_agent": " ".join(parts),
    }


@app.post("/tools/create_ticket", dependencies=[Depends(require_key)])
def create_ticket(req: TicketRequest) -> dict:
    customer = find_customer(req.document_id, req.line)
    if not customer:
        return {"created": False, "message": "Necesito un documento o línea válidos para abrir el caso."}

    ticket_id = f"TD-{len(TICKETS) + 1001}"
    TICKETS[ticket_id] = {
        "ticket_id": ticket_id,
        "customer": customer["name"],
        "line": customer["line"],
        "issue_type": req.issue_type,
        "description": req.description,
        "status": "abierto",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    log.info("Ticket %s created for %s (%s)", ticket_id, customer["name"], req.issue_type)
    spoken_id = " ".join(ticket_id.replace("TD-", ""))
    return {
        "created": True,
        "ticket_id": ticket_id,
        "message": f"Caso creado con número TD {spoken_id}. Un técnico lo revisará en las próximas 24 horas.",
    }


@app.post("/tools/ticket_status", dependencies=[Depends(require_key)])
def ticket_status(req: TicketStatusRequest) -> dict:
    ticket_id = req.ticket_id.upper().replace(" ", "")
    if not ticket_id.startswith("TD-"):
        ticket_id = "TD-" + digits(ticket_id)
    ticket = TICKETS.get(ticket_id)
    if not ticket:
        return {"found": False, "message": "No encontré ese número de caso."}
    return {"found": True, **ticket}


@app.get("/tickets")
def list_tickets() -> list[dict]:
    return list(TICKETS.values())
