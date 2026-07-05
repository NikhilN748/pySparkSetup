"""Least Count game state, reducer actions, and pure scoring (FEATURE.md §6).

State is a plain dict (JSON-serializable, mirrors the original app's shape):

    {
      "players": [{id, name, drawnCard, seatOrder}, ...],
      "rounds": [{"roundNumber": n, "scores": {playerId: int|None}, "declarerId": str?}, ...],
      "status": "playing" | "ended",
      "winnerId": str | None,
      "eliminationCap": int,   # out ABOVE this (200 ok, 201+ out)
      "dangerBand": int,       # total AT/ABOVE reads danger
      "declareMax": int,       # house rule snapshot taken at INIT
      "declarePenalty": int,
    }

Derived values (totals, leader, danger, elimination, winner) are never stored —
they are recomputed from the rounds on demand.
"""
from __future__ import annotations

import copy

from . import seating

MAX_ROUND_SCORE = 25
DECLARE_MAX = 7
DECLARE_PENALTY = 25
ELIMINATION_CAP = 200
DANGER_BAND = 170

GAME_ID = "least-count"


def empty_state() -> dict:
    return {
        "players": [],
        "rounds": [],
        "status": "playing",
        "winnerId": None,
        "eliminationCap": ELIMINATION_CAP,
        "dangerBand": DANGER_BAND,
        "declareMax": DECLARE_MAX,
        "declarePenalty": DECLARE_PENALTY,
    }


def clamp_score(value, max_score: int = MAX_ROUND_SCORE) -> int:
    """Clamp to 0..max_score and round; junk becomes 0."""
    try:
        n = int(round(float(value)))
    except (TypeError, ValueError):
        n = 0
    return max(0, min(max_score, n))


# ---------------------------------------------------------------- standings

def standings(state: dict) -> dict:
    """Map of playerId -> {total, roundsPlayed, isEliminated, isLeader,
    isTrailing, isDanger}. Leader/trailing only once active totals diverge;
    ties for lowest are all leaders, ties for highest all trailing."""
    cap = state["eliminationCap"]
    danger = state["dangerBand"]
    result = {}
    for p in state["players"]:
        pid = p["id"]
        cells = [r["scores"].get(pid) for r in state["rounds"]]
        played = [c for c in cells if c is not None]
        total = sum(played)
        result[pid] = {
            "total": total,
            "roundsPlayed": len(played),
            "isEliminated": total > cap,
            "isLeader": False,
            "isTrailing": False,
            "isDanger": total <= cap and total >= danger,
        }
    active = {pid: s["total"] for pid, s in result.items() if not s["isEliminated"]}
    if active and len(set(active.values())) > 1:
        low = min(active.values())
        high = max(active.values())
        for pid, total in active.items():
            if total == low:
                result[pid]["isLeader"] = True
            elif total == high:
                result[pid]["isTrailing"] = True
    return result


def compute_winner_ids(state: dict) -> list[str]:
    """All active players holding the lowest total (ties share the win).
    If everyone is somehow out, fall back to the lowest total overall."""
    st = standings(state)
    pool = {pid: s["total"] for pid, s in st.items() if not s["isEliminated"]}
    if not pool:
        pool = {pid: s["total"] for pid, s in st.items()}
    if not pool:
        return []
    low = min(pool.values())
    return [p["id"] for p in state["players"] if pool.get(p["id"]) == low]


def active_players(state: dict) -> list[dict]:
    st = standings(state)
    return [p for p in state["players"] if not st[p["id"]]["isEliminated"]]


def round_play_order(state: dict) -> list[dict]:
    """Seat rotation for the upcoming round with eliminated players filtered out."""
    upcoming = len(state["rounds"]) + 1
    st = standings(state)
    return [p for p in seating.seat_rotation(state["players"], upcoming)
            if not st[p["id"]]["isEliminated"]]


# ------------------------------------------------------------------ settle

def _settle(state: dict) -> dict:
    """Auto-end when only 2 active players remain — but only if the game
    started with more than 2 (a two-handed game must be ended manually)."""
    if state["status"] == "ended":
        return state
    if len(state["players"]) > 2 and len(active_players(state)) <= 2:
        state["status"] = "ended"
        winners = compute_winner_ids(state)
        state["winnerId"] = winners[0] if winners else None
    return state


def _revive_and_settle(state: dict) -> dict:
    state["status"] = "playing"
    state["winnerId"] = None
    return _settle(state)


# ----------------------------------------------------------------- actions

def init(players: list[dict], *, elimination_cap: int = ELIMINATION_CAP,
         danger_band: int = DANGER_BAND, declare_max: int = DECLARE_MAX,
         declare_penalty: int = DECLARE_PENALTY) -> dict:
    state = empty_state()
    state.update(
        players=copy.deepcopy(players),
        eliminationCap=elimination_cap,
        dangerBand=danger_band,
        declareMax=declare_max,
        declarePenalty=declare_penalty,
    )
    return state


def add_round(state: dict, scores: dict, declarer_id: str | None = None) -> dict:
    """Append a round. Ignored when ended; eliminated players get None."""
    if state["status"] == "ended":
        return state
    st = standings(state)
    round_scores = {}
    for p in state["players"]:
        pid = p["id"]
        if st[pid]["isEliminated"]:
            round_scores[pid] = None
        else:
            round_scores[pid] = clamp_score(scores.get(pid, 0))
    rnd = {"roundNumber": len(state["rounds"]) + 1, "scores": round_scores}
    if declarer_id is not None:
        rnd["declarerId"] = declarer_id
    state["rounds"].append(rnd)
    return _settle(state)


def edit_cell(state: dict, round_number: int, player_id: str, value) -> dict:
    """Fix a played (non-None) cell; revives an ended game and re-settles."""
    for rnd in state["rounds"]:
        if rnd["roundNumber"] == round_number:
            if rnd["scores"].get(player_id) is None:
                return state
            rnd["scores"][player_id] = clamp_score(value)
            return _revive_and_settle(state)
    return state


def undo_last_round(state: dict) -> dict:
    if not state["rounds"]:
        return state
    state["rounds"].pop()
    return _revive_and_settle(state)


def end_game(state: dict) -> dict:
    state["status"] = "ended"
    winners = compute_winner_ids(state)
    state["winnerId"] = winners[0] if winners else None
    return state


def load(state: dict, backup: dict) -> dict:
    """Replace state with a validated backup. An explicitly ended backup stays
    ended; a playing backup is re-settled."""
    new = copy.deepcopy(backup)
    if new["status"] != "ended":
        _settle(new)
    return new


def reset() -> dict:
    return empty_state()


# ------------------------------------------------------------ declare mode

def compute_declare_round(counts: dict, declarer_id: str, penalty: int = DECLARE_PENALTY) -> dict:
    """Score a declare round from raw hand counts (FEATURE.md §6.5A).

    Returns {"scores": {playerId: int}, "correct": bool}.
    Declarer is correct only if strictly lower than every other player: they
    score 0, everyone else takes their own count. Otherwise the declarer takes
    a flat +penalty, the true lowest among the others (all ties) score 0, and
    the rest take their own count.
    """
    others = {pid: c for pid, c in counts.items() if pid != declarer_id}
    declarer_count = counts[declarer_id]
    correct = all(declarer_count < c for c in others.values())
    scores = {}
    if correct:
        scores[declarer_id] = 0
        scores.update(others)
    else:
        scores[declarer_id] = penalty
        low = min(others.values()) if others else 0
        for pid, c in others.items():
            scores[pid] = 0 if c == low else c
    return {"scores": scores, "correct": correct}
