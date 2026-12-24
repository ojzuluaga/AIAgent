# AI Agents Lab — Oscar Zuluaga

Hands-on portfolio of AI agents I design and build, focused on **voice AI, telecom and enterprise customer experience**. Each project is self-contained, documented in English and runnable end to end.

Author: **Oscar Zuluaga** — 25+ years in telecom (SIP, SBC, IMS, 5G Core), leading Agentic AI innovation for operators. [LinkedIn](https://www.linkedin.com/in/oscar-zuluaga-58a2a62/)

## Roadmap

| # | Project | What it shows | Stack | Status |
|---|---------|---------------|-------|--------|
| 01 | [Telco voice agent](projects/01-telco-voice-agent/) | Spanish-language customer-care voice agent for a mobile operator, reachable by phone (Twilio and SIP trunk), calling a Python backend as tools | ElevenLabs Agents, Python, FastAPI, Twilio, SIP | In progress |
| 02 | [Outbound reminders & collections agent](projects/02-outbound-reminders-agent/) | Agent that places outbound calls in Spanish, reminds payments or appointments, logs the outcome and respects Colombia's legal calling hours | LiveKit Agents, Python, SIP trunk | In progress |
| 03 | [Scam Shield fraud agent](projects/03-scam-shield-agent/) | Inbound fraud-line voice agent that verifies the caller, stops an unrequested SIM swap, opens a fraud case and upsells a protection plan | ElevenLabs Agents, Python, FastAPI | In progress |
| 04 | AIOps incident agent | Agent that reads network alarms, groups them into incidents and proposes a root cause and next action | LLM API, Python | Planned |
| 05 | WhatsApp service agent | Text agent on WhatsApp that opens and tracks service requests | WhatsApp Business API, Python | Planned |
| 06 | Contact-center QA agent | Agent that scores recorded calls against a quality checklist and summarizes coaching points | Speech-to-text, LLM API, Python | Planned |

Status values: Planned → In progress → Demo ready.

## Repository layout

```
projects/
  01-telco-voice-agent/   one folder per project, each with its own README
```

## How each project is documented

Every project README answers the same questions: the use case, the architecture, how to run it locally, how to connect it to a phone number or channel, and what I would change for a real customer.
