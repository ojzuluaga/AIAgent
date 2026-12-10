from datetime import date, datetime
from pathlib import Path

from rules import BOGOTA, can_call_at, contacted_today, load_campaign, save_outcome


def at(year, month, day, hour, minute=0):
    return datetime(year, month, day, hour, minute, tzinfo=BOGOTA)


def test_weekday_window():
    assert can_call_at(at(2026, 12, 9, 7, 0))[0] is True        # Wednesday 7:00
    assert can_call_at(at(2026, 12, 9, 18, 59))[0] is True
    assert can_call_at(at(2026, 12, 9, 19, 0))[0] is False
    assert can_call_at(at(2026, 12, 9, 6, 59))[0] is False


def test_saturday_window():
    assert can_call_at(at(2026, 12, 12, 8, 0))[0] is True        # Saturday
    assert can_call_at(at(2026, 12, 12, 15, 0))[0] is False


def test_no_sundays_or_holidays():
    assert can_call_at(at(2026, 12, 13, 10))[0] is False         # Sunday
    assert can_call_at(at(2026, 12, 25, 10))[0] is False         # Christmas
    assert can_call_at(at(2026, 12, 8, 10))[0] is False          # Immaculate Conception


def test_campaign_validation(tmp_path: Path):
    csv_file = tmp_path / "c.csv"
    csv_file.write_text(
        "phone_number,customer_name,reminder_type,amount_due,due_date,appointment,consent\n"
        "+573001112233,Ana,payment,1000,2026-12-20,,yes\n"
        "3001112233,Luis,payment,1000,2026-12-20,,yes\n"
        "+573001112244,Eva,appointment,,,,yes\n"
        "+573001112255,Juan,payment,1000,2026-12-20,,no\n",
        encoding="utf-8",
    )
    contacts = load_campaign(csv_file)
    assert contacts[0].errors == []
    assert any("E.164" in e for e in contacts[1].errors)
    assert any("appointment" in e for e in contacts[2].errors)
    assert any("consent" in e for e in contacts[3].errors)


def test_one_contact_per_day(tmp_path: Path):
    outcomes = tmp_path / "outcomes.jsonl"
    save_outcome(outcomes, {"phone_number": "+573001112233", "outcome": "voicemail",
                            "timestamp": "2026-12-09T10:00:00-05:00"})
    assert contacted_today(outcomes, "+573001112233", date(2026, 12, 9)) is False
    save_outcome(outcomes, {"phone_number": "+573001112233", "outcome": "promised_payment",
                            "timestamp": "2026-12-09T11:00:00-05:00"})
    assert contacted_today(outcomes, "+573001112233", date(2026, 12, 9)) is True
    assert contacted_today(outcomes, "+573001112233", date(2026, 12, 10)) is False
