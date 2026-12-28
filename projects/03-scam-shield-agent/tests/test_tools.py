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


def test_call_start_matches_demo_caller(monkeypatch):
    import app.main as m
    monkeypatch.setattr(m, "DEMO_CALLER_NUMBER", "+57 300 555 1234")
    r = client.post("/webhooks/call_start", json={"caller_id": "+573005551234", "agent_id": "a", "called_number": "+12183079189",
                                                   "call_sid": "CA1", "conversation_id": "conv_1"}).json()
    assert r["type"] == "conversation_initiation_client_data"
    assert "matches" in r["dynamic_variables"]["caller_id_check"]
    call = client.get("/api/state").json()["call"]
    assert call["status"] == "live" and call["caller"] == "+57 ••• ••• 1234" and call["caller_id_match"]


def test_call_start_unknown_caller():
    r = client.post("/webhooks/call_start", json={"caller_id": "+14155550000"}).json()
    assert "does not match" in r["dynamic_variables"]["caller_id_check"]


def test_post_call_signature_and_evaluation(monkeypatch):
    import hashlib, hmac, json, time
    import app.main as m
    monkeypatch.setattr(m, "WEBHOOK_SECRET", "s3cret")
    body = json.dumps({"type": "post_call_transcription", "data": {
        "conversation_id": "conv_1", "metadata": {"call_duration_secs": 184},
        "analysis": {"call_successful": "success", "evaluation_criteria_results": {
            "customer_protected": {"criteria_id": "customer_protected", "result": "success"},
            "no_sensitive_data_requested": {"criteria_id": "no_sensitive_data_requested", "result": "success"}}}}})
    t = str(int(time.time()))
    sig = hmac.new(b"s3cret", f"{t}.{body}".encode(), hashlib.sha256).hexdigest()
    bad = client.post("/webhooks/post_call", content=body, headers={"ElevenLabs-Signature": f"t={t},v0=00"})
    assert bad.status_code == 401
    ok = client.post("/webhooks/post_call", content=body, headers={"ElevenLabs-Signature": f"t={t},v0={sig}"})
    assert ok.status_code == 200
    call = client.get("/api/state").json()["call"]
    assert call["status"] == "ended" and call["duration"] == 184
    assert [c["result"] for c in call["evaluation"]["criteria"]] == ["success", "success"]
