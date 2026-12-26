"""Talk to Pramaan Vaani: a Sarvam Voice Agent that answers questions about your findings, by voice or text.

The agent is made once in the Sarvam Voice Agents dashboard with the prompt in agent/AGENT_PROMPT.md. This
module starts a conversation with it and hands it the person's findings as the agent variable `findings`, so
every answer is grounded in this person's check. Needs SARVAM_ORG_ID, SARVAM_WORKSPACE_ID and SARVAM_AGENT_ID, and SARVAM_AGENT_KEY
when the agent lives in a different Sarvam account from SARVAM_API_KEY.
"""
from __future__ import annotations

import asyncio
import os

from pydantic import SecretStr
from sarvam_conv_ai_sdk import AsyncSamvaadAgent, InteractionConfig, InteractionType
from sarvam_conv_ai_sdk.messages.types import UserIdentifierType

from .sarvam import api_key


def configured() -> bool:
    return all(os.environ.get(k, "").strip() for k in ("SARVAM_ORG_ID", "SARVAM_WORKSPACE_ID", "SARVAM_AGENT_ID"))


def config(findings: list, kind: InteractionType = InteractionType.CHAT, sample_rate: int = 16000,
           version: int | None = None) -> InteractionConfig:
    extra = {"version": version} if version else {}
    return InteractionConfig(**extra,
        user_identifier_type=UserIdentifierType.CUSTOM, user_identifier="pramaan-vaani-demo",
        org_id=os.environ["SARVAM_ORG_ID"].strip(), workspace_id=os.environ["SARVAM_WORKSPACE_ID"].strip(),
        app_id=os.environ["SARVAM_AGENT_ID"].strip(), interaction_type=kind, sample_rate=sample_rate,
        agent_variables={"findings": " ".join(x["text"] for x in findings)})


async def chat(findings: list, questions: list, wait: float = 20.0) -> list:
    """Ask the agent each question in turn (text) and collect what it says back."""
    said: list = []

    async def on_text(msg):
        text = getattr(msg, "text", None) or getattr(msg, "content", None)
        if text:
            said.append(str(text))

    key = SecretStr(os.environ.get("SARVAM_AGENT_KEY", "").strip() or api_key())
    agent, errors = None, []
    # Try a text chat first, then a call session (an agent made as a phone agent may only allow calls),
    # each with the latest committed version and then with version 1 pinned.
    for kind in (InteractionType.CHAT, InteractionType.CALL):
        for version in (None, 1):
            a = AsyncSamvaadAgent(api_key=key, config=config(findings, kind, version=version), text_callback=on_text)
            try:
                await a.start()
                await a.wait_for_connect(timeout=15.0)
                agent = a
                print(f"connected: {kind.value}, version {version or 'latest'}")
                break
            except Exception as e:  # noqa: BLE001
                errors.append(f"{kind.value}/v{version or 'latest'}: {e}")
                try:
                    await a.stop()
                except Exception:  # noqa: BLE001
                    pass
        if agent:
            break
    if agent is None:
        raise RuntimeError("could not reach the agent: " + "; ".join(errors))
    turns = []
    try:
        await asyncio.sleep(3)  # let the greeting arrive
        greeting, said[:] = " ".join(said), []
        turns.append({"role": "agent", "text": greeting})
        for q in questions:
            await agent.send_text(q)
            for _ in range(int(wait * 2)):
                await asyncio.sleep(0.5)
                if said and not agent.is_connected():
                    break
            await asyncio.sleep(2)
            turns += [{"role": "person", "text": q}, {"role": "agent", "text": " ".join(said)}]
            said[:] = []
    finally:
        await agent.stop()
    return turns
