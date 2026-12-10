"""Run a reminder campaign: one outbound call per row of the campaign CSV.

Usage:
    python campaign.py data/campaign.csv --dry-run     # check the list, place no calls
    python campaign.py data/campaign.csv               # place the calls
    python campaign.py data/campaign.csv --delay 90    # seconds between calls (default 60)

Each call is a LiveKit agent dispatch with the contact's details as metadata.
Rows without consent, with invalid data, already contacted today, or outside the
legal calling window are skipped.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from livekit import api

from rules import can_call_at, contacted_today, load_campaign, now_bogota

load_dotenv(".env.local")

AGENT_NAME = "reminders-agent"
OUTCOMES_FILE = Path(os.getenv("OUTCOMES_FILE", "results/outcomes.jsonl"))


async def dispatch(lkapi: api.LiveKitAPI, metadata: dict) -> str:
    safe_number = re.sub(r"\D", "", metadata["phone_number"])
    room = f"call-{safe_number}-{int(time.time())}"
    await lkapi.agent_dispatch.create_dispatch(
        api.CreateAgentDispatchRequest(
            agent_name=AGENT_NAME,
            room=room,
            metadata=json.dumps(metadata, ensure_ascii=False),
        )
    )
    return room


async def main() -> None:
    parser = argparse.ArgumentParser(description="Outbound reminder campaign")
    parser.add_argument("csv", type=Path)
    parser.add_argument("--dry-run", action="store_true", help="Validate only, place no calls")
    parser.add_argument("--delay", type=int, default=60, help="Seconds between calls")
    args = parser.parse_args()

    allowed, reason = can_call_at(now_bogota())
    if not allowed and not args.dry_run:
        print(f"Not calling now: {reason}")
        return

    contacts = load_campaign(args.csv)
    to_call = []
    for contact in contacts:
        if contact.errors:
            print(f"SKIP {contact.phone_number or '?'} ({contact.customer_name}): {'; '.join(contact.errors)}")
        elif contacted_today(OUTCOMES_FILE, contact.phone_number):
            print(f"SKIP {contact.phone_number} ({contact.customer_name}): already contacted today")
        else:
            to_call.append(contact)

    print(f"\n{len(to_call)} of {len(contacts)} contacts ready to call. Calling window now: {reason}")
    if args.dry_run or not to_call:
        return

    async with api.LiveKitAPI() as lkapi:  # reads LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET
        for index, contact in enumerate(to_call, start=1):
            allowed, reason = can_call_at(now_bogota())
            if not allowed:
                print(f"Stopping: {reason}")
                break
            room = await dispatch(lkapi, contact.metadata())
            print(f"[{index}/{len(to_call)}] Calling {contact.customer_name} ({contact.phone_number}) in room {room}")
            if index < len(to_call):
                await asyncio.sleep(args.delay)


if __name__ == "__main__":
    asyncio.run(main())
