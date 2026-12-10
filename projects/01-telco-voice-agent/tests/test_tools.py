from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_lookup_by_line_with_country_code():
    body = client.post("/tools/lookup_customer", json={"line": "+57 300 111 2233"}).json()
    assert body["found"] is True
    assert body["name"] == "Laura Gómez"


def test_lookup_suspended_customer_mentions_balance():
    body = client.post("/tools/lookup_customer", json={"document_id": "3030303030"}).json()
    assert "suspendido" in body["summary_for_agent"]
    assert "95.000 pesos" in body["summary_for_agent"]


def test_lookup_unknown_customer():
    assert client.post("/tools/lookup_customer", json={"line": "3000000000"}).json()["found"] is False


def test_create_and_read_ticket():
    created = client.post(
        "/tools/create_ticket",
        json={"line": "3102223344", "issue_type": "sin_senal", "description": "No tengo señal en la casa"},
    ).json()
    assert created["created"] is True

    status = client.post("/tools/ticket_status", json={"ticket_id": created["ticket_id"]}).json()
    assert status["found"] is True
    assert status["status"] == "abierto"
