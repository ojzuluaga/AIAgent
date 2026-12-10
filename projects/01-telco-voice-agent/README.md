# 01 — Telco voice agent (ElevenLabs Agents + Python)

A Spanish-language customer-care voice agent for **TelcoDemo**, a fictional Colombian mobile and internet operator. Customers call a real phone number; the agent identifies them, answers questions about their plan and balance, opens fault tickets and hands the call to a human when needed.

Author: **Oscar Zuluaga**

## What it demonstrates

- A voice agent on **ElevenLabs Agents** with a production-style system prompt and escalation rules.
- A **Python (FastAPI) backend** the agent calls as tools during the call: customer lookup, ticket creation and ticket status.
- **Two telephony paths** into the same agent: an imported Twilio number (fastest) and a **SIP trunk**, the way an operator or contact center would connect its existing voice network.

## Architecture

```mermaid
flowchart LR
    caller([Caller]) -->|PSTN| tw[Twilio number]
    caller -->|PSTN| sip[Carrier SIP trunk / SBC]
    tw --> agent[ElevenLabs Agent<br/>Sofía]
    sip -->|SIP| agent
    agent -->|webhook tools<br/>HTTPS + API key| api[FastAPI backend<br/>/tools/*]
    api --> data[(Customers JSON<br/>Tickets)]
    agent -->|transfer| human([Human agent])
```

## Call flow

1. The customer calls; the call reaches the agent through Twilio or the SIP trunk.
2. Sofía greets the caller and asks for the phone line or ID document.
3. The agent calls `lookup_customer` and answers with the plan, balance and data left.
4. For a fault, it calls `create_ticket` and reads back the case number.
5. If the customer asks for a person, or the request is out of scope, the agent transfers the call.

## Project layout

```
app/main.py            backend with the three tools
data/customers.json    10 fictional customers
agent/system_prompt.md prompt to paste into ElevenLabs
agent/tools.md         how to configure each webhook tool
tests/test_tools.py    automated tests for the tools
```

## Step-by-step setup (no coding needed)

### 1. Deploy the backend (≈10 minutes)

1. Create a free account at [render.com](https://render.com) and sign in with GitHub.
2. Click **New + → Blueprint**, pick this repository and confirm. Render reads `render.yaml` at the repository root and creates the service `telcodemo-tools`.
3. When the deploy finishes, open `https://<your-service>.onrender.com/health`. You should see `"status": "ok"`.
4. In the service's **Environment** tab, copy the value of `TOOLS_API_KEY`. You will need it in step 2.

Note: the free plan sleeps after inactivity, so the first call after a pause can take ~30 seconds. Open `/health` a minute before a live demo.

### 2. Create the agent in ElevenLabs (≈20 minutes)

1. In ElevenLabs, go to **Agents → Create agent → Blank agent**. Name it "Sofía – TelcoDemo".
2. Language: Spanish. Pick a Latin American Spanish voice.
3. First message: `Hola, te habla Sofía de TelcoDemo. ¿Con quién tengo el gusto?`
4. Paste the contents of [`agent/system_prompt.md`](agent/system_prompt.md) into the system prompt.
5. Add the three webhook tools exactly as described in [`agent/tools.md`](agent/tools.md), using your Render URL and the `X-API-Key` header.
6. Enable the transfer system tool with your own phone number as the destination.
7. Test in the browser: say "mi línea es 300 111 2233" and ask for your balance.

### 3. Connect a phone number

- **Option A — Twilio (fastest):** buy a number in Twilio, then in ElevenLabs go to **Phone Numbers → Import number → From Twilio** and assign it to the agent.
- **Option B — SIP trunk:** in ElevenLabs go to **Phone Numbers → Import number → From SIP Trunk**, enter the number in E.164 format and your trunk details, then point your provider's or SBC's origination to ElevenLabs. Follow the [ElevenLabs SIP trunking guide](https://elevenlabs.io/docs/eleven-agents/phone-numbers/sip-trunking).

### 4. Record the demo

Call the number and run this script: identify as line `310 222 3344`, ask for your data balance, report "no tengo señal en la casa", note the case number, call again and ask for the case status, then ask for an advisor to trigger the transfer. Record a 2-minute screen video showing the call and the `/tickets` endpoint filling up.

## Test customers

| Line | Cédula | Scenario |
|------|--------|----------|
| 3001112233 | 1010101010 | Active, no balance due |
| 3102223344 | 2020202020 | Prepaid, low data |
| 3203334455 | 3030303030 | Suspended for non-payment |
| 3015556677 | 5050505050 | Business plan with balance due |

## Running it locally (optional)

```bash
cd projects/01-telco-voice-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q                          # 5 tests
uvicorn app.main:app --reload      # http://127.0.0.1:8000/docs
```

## What I would change for a real operator

- Replace the JSON file with the operator's CRM and ticketing APIs (for example via their BSS/OSS integration layer).
- Authenticate callers with an OTP or ANI matching before revealing account data.
- Keep data in-country and handle personal data under Colombia's Law 1581 (habeas data).
- Monitor latency per turn and tool call, and set fallbacks when a backend is slow.
- Route through the operator's SBC for SIP security, topology hiding and call admission control.
