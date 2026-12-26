"""Chat with the Pramaan Vaani voice agent about one demo pack and save the conversation to docs/demo/agent.json.

usage: SARVAM_API_KEY=... SARVAM_ORG_ID=... SARVAM_WORKSPACE_ID=... SARVAM_AGENT_ID=... python scripts/talk_to_agent.py
"""
import asyncio, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vaani.voice_agent import chat, configured

if not configured():
    raise SystemExit("Make the agent first: see agent/AGENT_PROMPT.md, then set SARVAM_ORG_ID, SARVAM_WORKSPACE_ID, SARVAM_AGENT_ID")
facts = json.loads(Path("docs/demo/results.json").read_text())["pack_000"]["facts"]
turns = asyncio.run(chat(facts, ["Why is my tax credit lower in the AIS?", "मुझे ब्याज के बारे में क्या करना चाहिए?"]))
for t in turns:
    print(f"{t['role']:>6}: {t['text']}")
Path("docs/demo/agent.json").write_text(json.dumps(turns, indent=1, ensure_ascii=False))
