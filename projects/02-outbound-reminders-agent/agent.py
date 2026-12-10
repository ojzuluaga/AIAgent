"""Outbound reminders and collections voice agent on LiveKit Agents.

The campaign script (campaign.py) dispatches this agent once per contact, with the
contact's details as JSON metadata. The agent places the call through a LiveKit
outbound SIP trunk, verifies it is speaking with the customer, gives the reminder,
records the outcome and hangs up.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import urllib.request
from pathlib import Path

from dotenv import load_dotenv
from livekit import agents, api
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    RunContext,
    TurnHandlingOptions,
    function_tool,
    get_job_context,
    inference,
)

from rules import save_outcome

load_dotenv(".env.local")
log = logging.getLogger("reminders-agent")

AGENT_NAME = "reminders-agent"
COMPANY = os.getenv("COMPANY_NAME", "TelcoDemo")
SIP_TRUNK_ID = os.getenv("SIP_OUTBOUND_TRUNK_ID", "")
OUTCOMES_FILE = Path(os.getenv("OUTCOMES_FILE", "results/outcomes.jsonl"))
RESULTS_WEBHOOK_URL = os.getenv("RESULTS_WEBHOOK_URL", "")

# Models served by LiveKit Inference. Check the current model list in the LiveKit
# docs and pick a Spanish voice for TTS_VOICE.
STT_MODEL = os.getenv("STT_MODEL", "deepgram/nova-3")
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-4.1-mini")
TTS_MODEL = os.getenv("TTS_MODEL", "cartesia/sonic-3")
TTS_VOICE = os.getenv("TTS_VOICE", "")


def pesos(amount: int | None) -> str:
    return f"{amount:,}".replace(",", ".") + " pesos" if amount else ""


def build_instructions(info: dict) -> str:
    name = info.get("customer_name", "el cliente")
    if info.get("reminder_type") == "appointment":
        purpose = (
            f"Recordarle su cita programada para {info.get('appointment')} y confirmar si asistirá "
            "o si necesita reprogramarla."
        )
    else:
        purpose = (
            f"Recordarle un saldo pendiente de {pesos(info.get('amount_due'))} con fecha límite "
            f"{info.get('due_date')}, y acordar una fecha de pago."
        )

    return f"""Eres Sofía, asistente virtual de {COMPANY} en Colombia. Estás haciendo una llamada saliente.
Hablas español colombiano, con frases cortas, tono amable y respetuoso. Nunca presionas ni amenazas.

Objetivo de la llamada: {purpose}

Pasos:
1. Cuando contesten, saluda y pregunta si hablas con {name}. Di que eres una asistente virtual de {COMPANY}.
2. Usa la herramienta confirm_identity con la respuesta. Si NO es {name}, no menciones el motivo de la
   llamada ni ningún dato de la cuenta: agradece, despídete y la llamada terminará.
3. Si es {name}, explica el motivo en una o dos frases.
4. Escucha la respuesta y registra el resultado con record_outcome:
   - Si se compromete a pagar, pide la fecha exacta y usa promised_payment con esa fecha.
   - Si dice que ya pagó, agradece, usa already_paid y dile que el pago puede tardar en reflejarse.
   - Si no está de acuerdo con el valor, usa dispute y dile que un asesor lo contactará.
   - Si confirma la cita, usa appointment_confirmed. Si quiere cambiarla, usa appointment_rescheduled
     y anota la preferencia en notes.
   - Si pide que lo llamen en otro momento, usa callback_requested y anota cuándo.
   - Si no quiere hablar o pide que no lo llamen más, respeta su decisión y usa refused.
5. Confirma lo acordado, despídete y usa end_call.

Reglas:
- Si contesta un buzón de voz o una grabación, usa detected_voicemail de inmediato.
- No des el monto ni detalles de la cuenta a nadie que no sea {name}.
- No pidas números de tarjeta, contraseñas ni datos bancarios. Para pagar, indica los canales oficiales de {COMPANY}.
- Lee montos en pesos y fechas en palabras.
- La llamada debe durar menos de tres minutos."""


def send_webhook(record: dict) -> None:
    if not RESULTS_WEBHOOK_URL:
        return

    def _post() -> None:
        try:
            req = urllib.request.Request(
                RESULTS_WEBHOOK_URL,
                data=json.dumps(record).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=5)
        except Exception as exc:  # noqa: BLE001 - never break the call for a webhook
            log.warning("Results webhook failed: %s", exc)

    threading.Thread(target=_post, daemon=True).start()


async def hangup() -> None:
    ctx = get_job_context()
    if ctx is not None:
        await ctx.delete_room()


class ReminderAgent(Agent):
    def __init__(self, info: dict) -> None:
        super().__init__(instructions=build_instructions(info))
        self.info = info
        self.outcome_saved = False

    def _save(self, outcome: str, promise_date: str = "", notes: str = "") -> None:
        record = save_outcome(
            OUTCOMES_FILE,
            {
                "phone_number": self.info.get("phone_number"),
                "customer_name": self.info.get("customer_name"),
                "reminder_type": self.info.get("reminder_type"),
                "outcome": outcome,
                "promise_date": promise_date or None,
                "notes": notes or None,
            },
        )
        self.outcome_saved = True
        log.info("Outcome: %s", record)
        send_webhook(record)

    @function_tool
    async def confirm_identity(self, context: RunContext, is_customer: bool) -> str:
        """Call after asking whether you are speaking with the customer.

        Args:
            is_customer: True if the person confirmed they are the customer, False otherwise.
        """
        if is_customer:
            return "Identidad confirmada. Explica el motivo de la llamada."
        self._save("wrong_person")
        return "No es el cliente. Agradece y despídete sin dar detalles; luego usa end_call."

    @function_tool
    async def record_outcome(
        self, context: RunContext, outcome: str, promise_date: str = "", notes: str = ""
    ) -> str:
        """Record the result of the conversation.

        Args:
            outcome: One of promised_payment, already_paid, appointment_confirmed,
                appointment_rescheduled, dispute, callback_requested, refused.
            promise_date: Payment or callback date in YYYY-MM-DD, if the customer gave one.
            notes: Short note in Spanish with anything the team should know.
        """
        self._save(outcome, promise_date, notes)
        return "Resultado registrado. Confirma lo acordado, despídete y usa end_call."

    @function_tool
    async def detected_voicemail(self, context: RunContext) -> str:
        """Call as soon as you reach a voicemail or answering machine."""
        self._save("voicemail")
        await context.session.say(
            f"Hola, te llamamos de {COMPANY}. Por favor comunícate con nosotros por nuestros canales "
            "oficiales. Gracias."
        )
        await context.wait_for_playout()
        await hangup()
        return "Mensaje dejado en el buzón."

    @function_tool
    async def end_call(self, context: RunContext) -> str:
        """End the call after saying goodbye."""
        if not self.outcome_saved:
            self._save("no_outcome")
        await context.wait_for_playout()
        await hangup()
        return "Llamada terminada."


server = AgentServer()


@server.rtc_session(agent_name=AGENT_NAME)
async def entrypoint(ctx: agents.JobContext) -> None:
    info = json.loads(ctx.job.metadata or "{}")
    phone_number = info.get("phone_number")
    if not phone_number or not SIP_TRUNK_ID:
        log.error("Missing phone_number in metadata or SIP_OUTBOUND_TRUNK_ID in the environment")
        ctx.shutdown()
        return

    try:
        await ctx.api.sip.create_sip_participant(
            api.CreateSIPParticipantRequest(
                room_name=ctx.room.name,
                sip_trunk_id=SIP_TRUNK_ID,
                sip_call_to=phone_number,
                participant_identity=phone_number,
                wait_until_answered=True,
            )
        )
    except api.SipCallError as exc:
        # 486 busy, 603 declined, 408/480 no answer, 5xx trunk problem
        log.warning("Call to %s failed: %s %s", phone_number, exc.sip_status_code, exc.sip_status)
        save_outcome(
            OUTCOMES_FILE,
            {
                "phone_number": phone_number,
                "customer_name": info.get("customer_name"),
                "reminder_type": info.get("reminder_type"),
                "outcome": "no_outcome",
                "notes": f"SIP {exc.sip_status_code} {exc.sip_status}",
            },
        )
        ctx.shutdown()
        return

    participant = await ctx.wait_for_participant(identity=phone_number)

    tts_kwargs = {"model": TTS_MODEL}
    if TTS_VOICE:
        tts_kwargs["voice"] = TTS_VOICE

    session = AgentSession(
        stt=inference.STT(model=STT_MODEL, language="es"),
        llm=inference.LLM(model=LLM_MODEL),
        tts=inference.TTS(**tts_kwargs),
        turn_handling=TurnHandlingOptions(turn_detection=inference.TurnDetector()),
    )
    # For outbound calls the callee speaks first ("¿Aló?"), so the agent waits.
    await session.start(room=ctx.room, participant=participant, agent=ReminderAgent(info))


if __name__ == "__main__":
    agents.cli.run_app(server)
