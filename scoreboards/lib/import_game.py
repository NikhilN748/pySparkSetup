"""Defensive backup-import validation (FEATURE.md §10).

A backup is user-supplied: possibly the wrong game's file, hand-edited, or an
older shape. Parsing returns (state, None) on success or (None, error message).
Anything that would break scoring (NaN, strings, out-of-range) is rejected,
never silently persisted; recoverable values are clamped into legal ranges.
"""
from __future__ import annotations

import json
import math

from . import least_count, spades
from .cards import PLACEHOLDER_CARD

ERR_NOT_JSON = "That file isn't valid JSON."
ERR_GENERIC = "This file isn't a valid game backup."
ERR_NUMBERS = "This backup has invalid score data and can't be loaded."


def _err_wrong_game(display_name: str) -> str:
    return (f"This looks like a different game's backup — it isn't a "
            f"{display_name} file.")


def _is_number(v) -> bool:
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and math.isfinite(v))


def _valid_player(p) -> bool:
    return (
        isinstance(p, dict)
        and isinstance(p.get("id"), str) and p["id"] != ""
        and isinstance(p.get("name"), str)
        and _is_number(p.get("seatOrder"))
    )


def _parse_players(raw) -> list[dict] | None:
    if not isinstance(raw, list) or not raw:
        return None
    players = []
    seen = set()
    for p in raw:
        if not _valid_player(p):
            return None
        if p["id"] in seen:
            return None  # ids must be unique
        seen.add(p["id"])
        card = p.get("drawnCard")
        if not (isinstance(card, dict) and isinstance(card.get("rank"), str)
                and isinstance(card.get("suit"), str)):
            card = dict(PLACEHOLDER_CARD)
        players.append({
            "id": p["id"],
            "name": p["name"],
            "drawnCard": card,
            "seatOrder": int(p["seatOrder"]),
        })
    return players


def _parse_common(data, display_name: str):
    """Shared structural checks. Returns (players, rounds, status) or an error string."""
    if not isinstance(data, dict):
        return ERR_GENERIC
    players = _parse_players(data.get("players"))
    if players is None:
        return ERR_GENERIC
    rounds = data.get("rounds")
    if not isinstance(rounds, list):
        return ERR_GENERIC
    status = data.get("status")
    if status not in ("playing", "ended"):
        return ERR_GENERIC
    return players, rounds, status


def parse_least_count(text: str):
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None, ERR_NOT_JSON

    common = _parse_common(data, "Least Count")
    if isinstance(common, str):
        return None, common
    players, raw_rounds, status = common
    ids = {p["id"] for p in players}

    rounds = []
    for i, rnd in enumerate(raw_rounds):
        if not (isinstance(rnd, dict) and _is_number(rnd.get("roundNumber"))
                and isinstance(rnd.get("scores"), dict)):
            return None, _err_wrong_game("Least Count")
        scores = {}
        for pid in ids:
            v = rnd["scores"].get(pid)
            if v is None:
                scores[pid] = None
            elif _is_number(v):
                scores[pid] = least_count.clamp_score(v)
            else:
                return None, ERR_NUMBERS
        clean = {"roundNumber": i + 1, "scores": scores}
        declarer = rnd.get("declarerId")
        if isinstance(declarer, str) and declarer in ids:
            clean["declarerId"] = declarer
        rounds.append(clean)

    state = least_count.empty_state()
    state["players"] = players
    state["rounds"] = rounds
    state["status"] = status
    winner = data.get("winnerId")
    state["winnerId"] = winner if isinstance(winner, str) and winner in ids else None
    for key, default in (("eliminationCap", least_count.ELIMINATION_CAP),
                         ("dangerBand", least_count.DANGER_BAND),
                         ("declareMax", least_count.DECLARE_MAX),
                         ("declarePenalty", least_count.DECLARE_PENALTY)):
        v = data.get(key)
        state[key] = int(v) if _is_number(v) else default
    return state, None


def parse_spades(text: str):
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None, ERR_NOT_JSON

    common = _parse_common(data, "Spades")
    if isinstance(common, str):
        return None, common
    players, raw_rounds, status = common
    ids = {p["id"] for p in players}

    rounds = []
    for i, rnd in enumerate(raw_rounds):
        n = i + 1
        if n > spades.TOTAL_ROUNDS:
            break
        if not (isinstance(rnd, dict) and _is_number(rnd.get("roundNumber"))
                and isinstance(rnd.get("entries"), dict)):
            return None, _err_wrong_game("Spades")
        entries = {}
        for pid in ids:
            e = rnd["entries"].get(pid)
            if e is None:
                entries[pid] = {"bid": 0, "tricks": 0}
                continue
            if not isinstance(e, dict):
                return None, _err_wrong_game("Spades")
            bid, tricks = e.get("bid"), e.get("tricks")
            if not (_is_number(bid) and _is_number(tricks)):
                return None, ERR_NUMBERS
            entries[pid] = {
                "bid": max(0, min(n, int(bid))),
                "tricks": max(0, min(n, int(tricks))),
            }
        rounds.append({"roundNumber": n, "entries": entries})

    state = spades.empty_state()
    state["players"] = players
    state["rounds"] = rounds
    state["status"] = status
    winner = data.get("winnerId")
    state["winnerId"] = winner if isinstance(winner, str) and winner in ids else None
    for key, default in (("bagLimit", spades.BAG_LIMIT),
                         ("bagPenalty", spades.BAG_PENALTY)):
        v = data.get(key)
        state[key] = int(v) if _is_number(v) and v > 0 else default

    editing = data.get("editingRound")
    saved = {r["roundNumber"] for r in rounds}
    state["editingRound"] = int(editing) if _is_number(editing) and int(editing) in saved else None

    # Rebuild the draft so every player has a clamped entry.
    n = state["editingRound"] or len(rounds) + 1
    raw_draft = data.get("draft") if isinstance(data.get("draft"), dict) else {}
    draft = {}
    for pid in ids:
        e = raw_draft.get(pid)
        if isinstance(e, dict) and _is_number(e.get("bid")) and _is_number(e.get("tricks")):
            draft[pid] = {"bid": max(0, min(n, int(e["bid"]))),
                          "tricks": max(0, min(n, int(e["tricks"])))}
        else:
            draft[pid] = {"bid": 0, "tricks": 0}
    state["draft"] = draft
    state["stashedDraft"] = None
    return state, None
