"""Local-first persistence (FEATURE.md §3.3, adapted for Streamlit).

The original app mirrors state into the browser's localStorage; a Streamlit
server has no localStorage, so state is mirrored into small JSON files next to
the app instead. All storage errors are swallowed — if the disk is unavailable,
play continues in memory for the session.
"""
from __future__ import annotations

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / ".data"

KEY_LEAST_COUNT = "cgs.least-count.v1"
KEY_SPADES = "cgs.spades.v1"
KEY_SETTINGS = "cgs.settings.v2"
KEY_HISTORY = "cgs.history.v1"


def _path(key: str) -> Path:
    return DATA_DIR / (key.replace("/", "_") + ".json")


def load(key: str, default=None):
    try:
        return json.loads(_path(key).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save(key: str, value) -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        _path(key).write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def merge_over(default: dict, stored) -> dict:
    """Deep-merge stored JSON over defaults so older persisted shapes gain
    defaults for newly added fields."""
    if not isinstance(stored, dict):
        return json.loads(json.dumps(default))
    out = {}
    for k, v in default.items():
        if isinstance(v, dict):
            out[k] = merge_over(v, stored.get(k))
        elif k in stored:
            out[k] = stored[k]
        else:
            out[k] = v
    for k, v in stored.items():
        if k not in out:
            out[k] = v
    return out
