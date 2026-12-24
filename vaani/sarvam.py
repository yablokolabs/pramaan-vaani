"""One Sarvam client for the whole project, with the key read from the environment."""
from __future__ import annotations

import os

from sarvamai import SarvamAI


def api_key() -> str:
    raw = os.environ.get("SARVAM_API_KEY", "")
    return raw.strip().strip('"').strip("'").strip()


def client() -> SarvamAI:
    key = api_key()
    if not key:
        raise SystemExit("SARVAM_API_KEY is not set. Add it to .env or as a repository secret.")
    return SarvamAI(api_subscription_key=key, timeout=180)


def as_dict(obj):
    """SDK responses are pydantic models; turn them into plain dicts for saving and parsing."""
    if obj is None or isinstance(obj, (dict, list, str, int, float, bool)):
        return obj
    for m in ("model_dump", "dict"):
        if hasattr(obj, m):
            try:
                return getattr(obj, m)()
            except TypeError:
                pass
    return str(obj)
