# 02 — Outbound reminders & collections agent (LiveKit Agents)

A voice agent that **places outbound calls** in Spanish to remind customers about a payment due or an upcoming appointment, records the outcome of each call (payment promise, already paid, dispute, reschedule, callback, refusal) and hangs up. A campaign script reads a CSV and calls each contact, respecting Colombia's legal calling hours for collections.

Author: **Oscar Zuluaga**

## What it demonstrates

- **LiveKit Agents (Python)** with an STT → LLM → TTS pipeline served by LiveKit Inference.
- **Outbound telephony over SIP:** the agent dials through a LiveKit outbound SIP trunk (Twilio, Telnyx or another carrier) and only starts talking once the call is answered.
- **Function tools** that the LLM calls mid-conversation: identity check, outcome logging, voicemail handling and hang-up.
- **Compliance by design:** calling window and holidays from Colombia's Law 2300 of 2023, one contact per day, consent required, and no account details disclosed to anyone but the customer.

## Architecture

```mermaid
flowchart LR
    csv[(campaign.csv)] --> camp[campaign.py<br/>rules + dispatch]
    camp -->|agent dispatch<br/>+ JSON metadata| lk[LiveKit Cloud]
    lk --> agent[agent.py<br/>ReminderAgent]
    agent -->|CreateSIPParticipant| trunk[Outbound SIP trunk<br/>Twilio / Telnyx]
    trunk -->|PSTN| phone([Customer phone])
    agent -->|record_outcome| out[(outcomes.jsonl<br/>+ optional webhook)]
```

## Call flow

1. `campaign.py` checks the calling window, consent and "already contacted today", then dispatches the agent with the contact's data.
2. The agent dials the customer and waits for the answer.
3. It asks whether it is speaking with the customer. If not, it says goodbye without revealing anything.
4. It gives the reminder, listens and records the outcome with the payment or callback date.
5. On voicemail it leaves a neutral message (no amounts) and hangs up.

## Project layout

```
agent.py                        the voice agent (LiveKit Agents)
campaign.py                     runs a campaign from a CSV
rules.py                        calling window, holidays, CSV validation, outcome log
data/campaign.csv               sample campaign (replace with your own number to test)
outbound-trunk.example.json     template to create the SIP trunk in LiveKit
.env.example                    environment variables to fill in
tests/test_rules.py             tests for the compliance rules
```

## Step-by-step setup

### 1. Accounts (≈15 minutes)

1. Create a free project at [cloud.livekit.io](https://cloud.livekit.io). In **Settings → API Keys**, copy the URL, API key and secret.
2. Install the LiveKit CLI ([instructions](https://docs.livekit.io/home/cli/)) and run `lk cloud auth`.
3. Create a SIP trunk at your carrier for outbound calls. With Twilio: **Elastic SIP Trunking → Create trunk → Termination**, set a termination URI and a credential list, and buy a number for caller ID.

### 2. Connect the trunk to LiveKit (≈5 minutes)

1. Copy `outbound-trunk.example.json` to `outbound-trunk.json` and fill in your trunk address, caller-ID number and SIP credentials.
2. Run `lk sip outbound create outbound-trunk.json`.
3. Run `lk sip outbound list` and copy the trunk ID (`ST_...`).

### 3. Configure and run the agent (≈10 minutes)

```bash
cd projects/02-outbound-reminders-agent
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env.local                            # then fill in the values
pytest -q                                             # 5 tests should pass
python agent.py dev                                   # leaves the agent waiting for calls
```

### 4. Place a test call to your own phone

In a second terminal, with the agent running:

```bash
lk dispatch create --new-room --agent-name reminders-agent \
  --metadata '{"phone_number": "+57YOURNUMBER", "customer_name": "Oscar Zuluaga", "reminder_type": "payment", "amount_due": 95000, "due_date": "2026-12-20"}'
```

Answer, say "¿Aló?", and try the scenarios: promise to pay on a date, say you already paid, say "no soy yo", or let it go to voicemail.

### 5. Run a campaign

1. Edit `data/campaign.csv`: put your own number in the first row. Only rows with `consent=yes` are called.
2. Check the list without calling: `python campaign.py data/campaign.csv --dry-run`
3. Run it: `python campaign.py data/campaign.csv --delay 60`
4. Read the results in `results/outcomes.jsonl`.

### 6. Deploy to LiveKit Cloud (optional)

Run `lk agent create` from this folder to deploy the agent so it runs without your computer, and set the same environment variables in the LiveKit Cloud dashboard. In the cloud the outcomes file is not reachable, so set `RESULTS_WEBHOOK_URL` (for example a Google Sheets or Make.com webhook) to collect results.

## Compliance rules built in

| Rule | Where |
|------|-------|
| Calls only Monday–Friday 7:00–19:00 and Saturday 8:00–15:00, Bogotá time | `rules.can_call_at` |
| No calls on Sundays or Colombian public holidays | `rules.can_call_at` |
| One contact per day per customer after a real conversation | `rules.contacted_today` |
| Only contacts with explicit consent are called | `rules.load_campaign` |
| No debt details to third parties or on voicemail | agent instructions and tools |
| The customer can refuse further calls | `refused` outcome |

Based on Law 2300 of 2023. A real deployment also needs the weekly channel limit, an opt-out registry and legal review.

## What I would change for a real operator

- Pull the campaign from the billing system and push outcomes to the CRM instead of CSV and JSON files.
- Offer a payment link by SMS or WhatsApp at the end of the call (on a channel the customer authorized).
- Add answering-machine detection at the SIP level and retry rules per outcome.
- Route through the operator's SBC and use its own numbering for caller ID.
- Track contact rate, promise-to-pay rate and kept-promise rate per campaign.
