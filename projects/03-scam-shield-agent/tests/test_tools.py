from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def setup_function():
    client.post("/demo/reset")


def verify():
    r = client.post("/tools/verify_customer",
                    json={"full_name": "laura gomez", "line_last4": "2233", "birth_year": "1988"})
    return r.json()


def test_verify_ok_and_wrong_year():
    assert verify()["verified"] is True
    bad = client.post("/tools/verify_customer",
                      json={"full_name": "Laura", "line_last4": "2233", "birth_year": "1990"}).json()
    assert bad["verified"] is False


def test_golden_path():
    cid = verify()["customer_id"]
    pending = client.post("/tools/get_pending_requests", json={"customer_id": cid}).json()["pending"]
    assert pending[0]["request_id"] == "SW-5521"
    assert client.post("/tools/block_sim_swap", json={"customer_id": cid, "request_id": "sw-5521"}).json()["blocked"]
    case = client.post("/tools/create_fraud_case",
                       json={"customer_id": cid, "summary": "Customer did not request the SIM swap."}).json()
    assert case["case_id"].startswith("FR-") and case["sms_sent"]
    assert client.post("/tools/activate_scam_shield", json={"customer_id": cid}).json()["activated"]
    assert client.post("/tools/get_pending_requests", json={"customer_id": cid}).json()["pending"] == []


def test_block_twice_and_console():
    cid = verify()["customer_id"]
    client.post("/tools/block_sim_swap", json={"customer_id": cid, "request_id": "SW-5521"})
    again = client.post("/tools/block_sim_swap", json={"customer_id": cid, "request_id": "SW-5521"}).json()
    assert again["blocked"] is False
    assert "Fraud Console" in client.get("/").text
