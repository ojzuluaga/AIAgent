# 03 · Scam Shield — stopping SIM swap fraud in one call

ElevenLabs voice agent (Ava) for a Colombian mobile operator, TelcoDemo. Built as the ElevenLabs Enterprise Solutions Engineer take-home.

## The story

1. **Monday** – Laura answers a fake survey. A scammer collects her name, ID and birth year.
2. **Thursday 9:00** – the scammer asks for a replacement SIM in her name at a TelcoDemo store.
3. **9:01** – TelcoDemo puts the swap on hold for 30 minutes and texts Laura: *"A SIM replacement was requested on your line. If it wasn't you, call the fraud line."*
4. **9:05** – Laura calls. Ava verifies her, finds request SW-5521, blocks it, opens a fraud case, texts the case number, tells her what to do with her bank and offers Scam Shield.

The scammer never gets the SIM, so he never gets Laura's bank codes.

## What's in here

| Path | What it is |
|------|-----------|
| `agent/system_prompt.md` | First message, system prompt and tool definitions to paste into ElevenLabs |
| `agent/system_prompt_outbound.md` | Plan B: Ava calls the customer instead |
| `knowledge_base/scam_playbook.md` | Fraud playbook uploaded to the agent's knowledge base |
| `app/main.py` | FastAPI backend with the 5 webhook tools and a live fraud console |
| `data/demo_data.json` | Fictional customers and the pending SIM request |
| `tests/test_tools.py` | Tests for the full golden path |

## Run it

**Deploy:** in Render, New + → Blueprint → this repository. It creates `scam-shield-tools`. Copy the service URL and the generated `TOOLS_API_KEY` from Environment.

**Locally:**

```bash
cd projects/03-scam-shield-agent
pip install -r requirements.txt
uvicorn app.main:app --reload    # console at http://localhost:8000
python -m pytest -q
```

**Before each demo take:** `curl -X POST https://<url>/demo/reset` and open `https://<url>/` next to the call. The console shows the request switching from *on hold* to *blocked*, the case and the SMS as Ava works.

## Demo caller (fictional)

Laura Gómez · line ending **2233** · born **1988**
