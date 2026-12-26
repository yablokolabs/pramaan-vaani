"""Talk to the Pramaan Vaani voice agent about one demo pack and save the conversation.

Writes docs/demo/agent/agent.json and the agent's spoken answers as docs/demo/agent/a<N>.mp3. The questions are
the recorded sample questions in docs/demo/ask/ (Hindi and Telugu), streamed in as speech.
usage: SARVAM_API_KEY=... SARVAM_ORG_ID=... SARVAM_WORKSPACE_ID=... SARVAM_AGENT_ID=... [SARVAM_AGENT_KEY=...] python scripts/talk_to_agent.py
"""
import asyncio, json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vaani.voice_agent import chat, configured

if not configured():
    raise SystemExit("Make the agent first: see agent/AGENT_PROMPT.md, then set SARVAM_ORG_ID, SARVAM_WORKSPACE_ID, SARVAM_AGENT_ID")
facts = json.loads(Path("docs/demo/results.json").read_text())["pack_000"]["facts"]
out = Path("docs/demo/agent"); out.mkdir(parents=True, exist_ok=True)
turns = asyncio.run(chat(facts, ["docs/demo/ask/q0.mp3", "docs/demo/ask/q1.mp3"]))
saved, n = [], 0
for t in turns:
    audio, rate = t.pop("audio", b""), t.pop("rate", 16000)
    if audio:
        f = out / f"a{n}.mp3"; n += 1
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(rate), "-ac", "1", "-i", "-",
                        "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                        "-b:a", "64k", str(f)], input=audio, check=True)
        t["audio"] = f"agent/{f.name}"
    print(f"{t['role']:>6}: {t['text']}")
    saved.append(t)
(out / "agent.json").write_text(json.dumps(saved, indent=1, ensure_ascii=False))
