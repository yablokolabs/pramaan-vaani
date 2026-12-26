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


def pcm16(path: str, rate: int = 16000) -> bytes:
    """Decode an audio file to raw 16-bit mono PCM (needs ffmpeg)."""
    import subprocess
    return subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(rate), "-"],
                          check=True, capture_output=True).stdout


async def chat(findings: list, questions: list, wait: float = 25.0) -> list:
    """Talk to the agent and collect each turn.

    A question is either text or a path to an audio file. In a call session the agent only listens, so audio
    questions are streamed in as speech at real-time pace; the agent's words come back as transcripts and its
    voice as audio, which is kept per turn under the key "audio" (raw 16-bit PCM bytes, with "rate")."""
    import time
    seen = {"t": time.monotonic(), "first": time.monotonic()}
    said: list = []
    heard: list = []
    voice = bytearray()
    rate = {"r": 16000}

    async def on_text(msg):
        text = getattr(msg, "text", None) or getattr(msg, "content", None)
        if text:
            said.append(str(text))

    async def on_transcript(msg):
        print(f"[{msg.role}] {msg.content}", flush=True)
        (said if str(msg.role) == "bot" else heard).append(msg.content)

    async def on_event(msg):
        print(f"[event] {getattr(msg, 'type', '')} {str(msg)[:160]}", flush=True)

    async def on_audio(msg):
        import base64
        if msg.audio_base64:
            if not voice:
                seen["first"] = time.monotonic()
            voice.extend(base64.b64decode(msg.audio_base64))
            if msg.sample_rate:
                rate["r"] = int(msg.sample_rate)

    key = SecretStr(os.environ.get("SARVAM_AGENT_KEY", "").strip() or api_key())
    agent, kind, errors = None, None, []
    # Try a text chat first, then a call session (an agent made as a phone agent may only allow calls),
    # each with the latest committed version and then with version 1 pinned.
    for k in (InteractionType.CHAT, InteractionType.CALL):
        for version in (None, 1):
            a = AsyncSamvaadAgent(api_key=key, config=config(findings, k, version=version), text_callback=on_text,
                                  transcript_callback=on_transcript, audio_callback=on_audio,
                                  event_callback=on_event)
            try:
                await a.start()
                await a.wait_for_connect(timeout=15.0)
                agent, kind = a, k
                print(f"connected: {k.value}, version {version or 'latest'}")
                break
            except Exception as e:  # noqa: BLE001
                errors.append(f"{k.value}/v{version or 'latest'}: {e}")
                try:
                    await a.stop()
                except Exception:  # noqa: BLE001
                    pass
        if agent:
            break
    if agent is None:
        raise RuntimeError("could not reach the agent: " + "; ".join(errors))

    def take(role: str, extra: dict | None = None) -> dict:
        # a reply can arrive as a partial transcript and then the full one: keep the longest
        t = {"role": role, "text": max(said, key=len, default="").strip(), "audio": bytes(voice), "rate": rate["r"]}
        said[:] = []
        voice.clear()
        return t

    async def settle(limit: float = 45.0):
        # wait for the agent to start answering, then until nothing new has arrived for 3 s (at most `limit` s)
        begin, n0 = time.monotonic(), (len(said), len(voice))
        while time.monotonic() - begin < limit:
            await asyncio.sleep(0.5)
            n = (len(said), len(voice))
            if n != n0:
                seen["t"], n0 = time.monotonic(), n
            elif n != (0, 0) and time.monotonic() - seen["t"] > 3:
                break
        # audio arrives faster than it plays: wait until the agent has finished speaking before talking over it
        spoken = len(voice) / 2 / rate["r"]
        left = spoken - (time.monotonic() - seen["first"])
        if left > 0:
            await asyncio.sleep(left + 1.0)

    turns = []
    try:
        await settle()
        print(f"greeting: {len(voice)} audio bytes, text: {' '.join(said)[:200]}", flush=True)
        turns.append(take("agent"))
        silence = b"\x00\x00" * 16000
        for q in questions:
            if not agent.is_connected():
                print("the agent ended the call", flush=True)
                break
            if str(q).lower().endswith((".mp3", ".wav")):
                pcm = b"\x00\x00" * 24000 + pcm16(str(q))  # 1.5 s lead-in so the start isn't clipped
                step = 3200  # 100 ms at 16 kHz
                for i in range(0, len(pcm), step):
                    if not agent.is_connected():
                        break
                    await agent.send_audio(pcm[i:i + step])
                    await asyncio.sleep(0.1)
                for _ in range(15):  # 1.5 s of silence so the agent knows the person stopped
                    if not agent.is_connected():
                        break
                    await agent.send_audio(silence[:step])
                    await asyncio.sleep(0.1)
            else:
                await agent.send_text(q)
            await settle()
            await asyncio.sleep(1)
            turns.append({"role": "person", "text": " ".join(heard).strip() or str(q), "asked": str(q)})
            heard[:] = []
            turns.append(take("agent"))
    finally:
        try:
            await agent.stop()
        except Exception:  # noqa: BLE001
            pass
    return turns
