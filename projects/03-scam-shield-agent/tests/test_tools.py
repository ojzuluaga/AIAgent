from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def setup_function():
    client.post("/demo/reset")


def verify():
    r = client.post("/tools/verify_customer",
                    json={"full_name": "daniel restrepo", "line_last4": "2233", "birth_year": "1988"})
    return r.json()


def test_verify_ok_and_wrong_year():
    assert verify()["verified"] is True
    bad = client.post("/tools/verify_customer",
                      json={"full_name": "Daniel", "line_last4": "2233", "birth_year": "1990"}).json()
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


def test_follow_conversation_fills_transcript_and_evaluation(monkeypatch):
    import asyncio
    import httpx
    import app.main as m
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        live = calls["n"] == 1
        body = {"status": "in-progress" if live else "done",
                "transcript": [{"role": "agent", "message": "Hi, you've reached TelcoDemo's fraud line.", "time_in_call_secs": 0},
                               {"role": "user", "message": "Someone asked for a new SIM, it wasn't me.", "time_in_call_secs": 4},
                               {"role": "agent", "message": None, "time_in_call_secs": 20,
                                "tool_calls": [{"tool_name": "verify_customer", "request_id": "1", "params_as_json": "{}",
                                                "tool_has_been_called": True}]}],
                "metadata": {"call_duration_secs": 150},
                "analysis": None if live else {"call_successful": "success", "evaluation_criteria_results": {
                    "customer_protected": {"criteria_id": "customer_protected", "result": "success", "rationale": "ok"}}}}
        return httpx.Response(200, json=body)

    real_client = httpx.AsyncClient
    monkeypatch.setattr(m.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(handler)))
    real_sleep = asyncio.sleep
    monkeypatch.setattr(m.asyncio, "sleep", lambda s: real_sleep(0))
    m.STATE["call"] = {"status": "live", "conversation_id": "conv_9", "started_at": 0}
    asyncio.run(m.follow_conversation("conv_9"))
    call = m.STATE["call"]
    assert call["status"] == "ended" and call["duration"] == 150
    assert [l["role"] for l in call["transcript"]] == ["agent", "user", "agent"]
    assert call["transcript"][2]["tools"] == ["verify_customer"]
    assert call["evaluation"]["criteria"][0]["result"] == "success"


def test_web_call_start_and_end():
    r = client.post("/demo/web_call_start", json={"conversation_id": "conv_web1"})
    assert r.status_code == 200
    call = client.get("/api/state").json()["call"]
    assert call["status"] == "live" and call["caller"] == "web call"
    client.post("/demo/web_call_end", json={"conversation_id": "conv_web1"})
    assert client.get("/api/state").json()["call"]["status"] == "ended"
    assert client.get("/static/vendor/elevenlabs-client-1.45.0.js").status_code == 200
