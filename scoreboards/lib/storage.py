"""Local-first persistence (FEATURE.md §3.3, adapted for Streamlit).

The original app mirrors state into the browser's localStorage; a Streamlit
server has no localStorage, so state is mirrored into small JSON files next to
the app instead. Storage errors never interrupt play — if the disk is
unavailable, the game continues in memory for the session — but they are
logged so persistent problems are diagnosable.

Note: these files are shared by every browser session connected to this
server. That matches the intended setup (one phone drives the score, the TV
mirrors it); a second device opening the same game page will read and write
the same state.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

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
    except FileNotFoundError:
        return default
    except (OSError, ValueError):
        logger.warning("Could not load state for %r; using default", key, exc_info=True)
        return default


def save(key: str, value) -> None:
    """Write via a temp file + atomic replace so a crash mid-write can never
    leave a truncated (unreadable) state file behind."""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        path = _path(key)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        logger.warning("Could not persist state for %r; continuing in memory", key,
                       exc_info=True)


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
