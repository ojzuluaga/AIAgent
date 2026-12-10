"""Business and compliance rules for outbound reminder and collection calls.

Calling window follows Colombia's Law 2300 of 2023 ("Dejen de fregar"):
  - Monday to Friday, 7:00 a.m. to 7:00 p.m.
  - Saturday, 8:00 a.m. to 3:00 p.m.
  - No contact on Sundays or public holidays.
  - Once there has been direct contact, no more than one contact per day.

Review these rules with your legal team before calling real customers.
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

import holidays

BOGOTA = ZoneInfo("America/Bogota")
CO_HOLIDAYS = holidays.country_holidays("CO")

WEEKDAY_WINDOW = (time(7, 0), time(19, 0))
SATURDAY_WINDOW = (time(8, 0), time(15, 0))

E164 = re.compile(r"^\+[1-9]\d{7,14}$")

OUTCOMES = {
    "promised_payment",     # customer commits to pay on a date
    "already_paid",         # customer says they already paid
    "appointment_confirmed",
    "appointment_rescheduled",
    "dispute",              # customer disagrees with the amount or the debt
    "callback_requested",
    "wrong_person",         # the person who answered is not the customer
    "voicemail",
    "refused",              # customer does not want to talk or asks not to be called
    "no_outcome",
}


def now_bogota() -> datetime:
    return datetime.now(BOGOTA)


def can_call_at(moment: datetime) -> tuple[bool, str]:
    """Return (allowed, reason) for placing a call at a given moment."""
    local = moment.astimezone(BOGOTA)
    day: date = local.date()
    clock = local.time()

    if day in CO_HOLIDAYS:
        return False, f"{day} is a public holiday in Colombia ({CO_HOLIDAYS.get(day)})"
    weekday = local.weekday()  # Monday = 0
    if weekday == 6:
        return False, "No calls on Sundays"
    start, end = SATURDAY_WINDOW if weekday == 5 else WEEKDAY_WINDOW
    if not (start <= clock < end):
        return False, f"Outside the allowed window {start:%H:%M}-{end:%H:%M} (Bogotá time)"
    return True, "ok"


@dataclass
class Contact:
    phone_number: str
    customer_name: str
    reminder_type: str  # "payment" or "appointment"
    amount_due: Optional[int] = None
    due_date: Optional[str] = None
    appointment: Optional[str] = None
    consent: bool = False
    errors: list[str] = field(default_factory=list)

    def metadata(self) -> dict:
        return {
            "phone_number": self.phone_number,
            "customer_name": self.customer_name,
            "reminder_type": self.reminder_type,
            "amount_due": self.amount_due,
            "due_date": self.due_date,
            "appointment": self.appointment,
        }


def load_campaign(path: Path) -> list[Contact]:
    """Read the campaign CSV and validate each row."""
    contacts: list[Contact] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            amount = (row.get("amount_due") or "").strip()
            contact = Contact(
                phone_number=(row.get("phone_number") or "").replace(" ", "").strip(),
                customer_name=(row.get("customer_name") or "").strip(),
                reminder_type=(row.get("reminder_type") or "").strip().lower(),
                amount_due=int(amount) if amount.isdigit() else None,
                due_date=(row.get("due_date") or "").strip() or None,
                appointment=(row.get("appointment") or "").strip() or None,
                consent=(row.get("consent") or "").strip().lower() in {"yes", "si", "sí", "true", "1"},
            )
            if not E164.match(contact.phone_number):
                contact.errors.append("phone_number must be in E.164 format, e.g. +573001112233")
            if not contact.customer_name:
                contact.errors.append("customer_name is empty")
            if contact.reminder_type not in {"payment", "appointment"}:
                contact.errors.append("reminder_type must be 'payment' or 'appointment'")
            if contact.reminder_type == "payment" and contact.amount_due is None:
                contact.errors.append("payment reminders need amount_due")
            if contact.reminder_type == "appointment" and not contact.appointment:
                contact.errors.append("appointment reminders need appointment")
            if not contact.consent:
                contact.errors.append("no consent to be contacted by phone")
            contacts.append(contact)
    return contacts


def contacted_today(outcomes_file: Path, phone_number: str, today: Optional[date] = None) -> bool:
    """True if this number already had a call with an outcome today (one contact per day)."""
    if not outcomes_file.exists():
        return False
    today = today or now_bogota().date()
    for line in outcomes_file.read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if record.get("phone_number") != phone_number:
            continue
        when = datetime.fromisoformat(record["timestamp"]).astimezone(BOGOTA).date()
        if when == today and record.get("outcome") not in {"voicemail", "no_outcome"}:
            return True
    return False


def save_outcome(outcomes_file: Path, record: dict) -> dict:
    """Append one call outcome as a JSON line."""
    if record.get("outcome") not in OUTCOMES:
        record["outcome"] = "no_outcome"
    record.setdefault("timestamp", now_bogota().isoformat(timespec="seconds"))
    outcomes_file.parent.mkdir(parents=True, exist_ok=True)
    with outcomes_file.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record
