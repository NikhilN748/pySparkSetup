"""Spades game state, reducer actions, and pure scoring (FEATURE.md §7).

State is a plain dict (JSON-serializable):

    {
      "players": [...],
      "rounds": [{"roundNumber": n, "entries": {playerId: {"bid": b, "tricks": t}}}, ...],
      "draft": {playerId: {"bid": b, "tricks": t}},
      "editingRound": int | None,
      "stashedDraft": draft | None,
      "status": "playing" | "ended",
      "winnerId": str | None,
      "bagLimit": int,
      "bagPenalty": int,
    }

The app records bids and tricks won and computes score — it does not simulate
trick-taking. Totals are always rebuilt by replaying every saved round in
order, never incrementally.
"""
from __future__ import annotations

import copy

TOTAL_ROUNDS = 13
BAG_LIMIT = 5
BAG_PENALTY = 50

GAME_ID = "spades"


def empty_draft(players: list[dict]) -> dict:
    return {p["id"]: {"bid": 0, "tricks": 0} for p in players}


def empty_state() -> dict:
    return {
        "players": [],
        "rounds": [],
        "draft": {},
        "editingRound": None,
        "stashedDraft": None,
        "status": "playing",
        "winnerId": None,
        "bagLimit": BAG_LIMIT,
        "bagPenalty": BAG_PENALTY,
    }


def _clamp(value, lo: int, hi: int) -> int:
    try:
        n = int(round(float(value)))
    except (TypeError, ValueError):
        n = 0
    return max(lo, min(hi, n))


# ----------------------------------------------------------------- scoring

def round_score(round_number: int, bid: int, tricks: int) -> int:
    """Round-13 nil is ±100; nil in rounds 1-12 scores 0 (b*10 = 0); otherwise
    made contracts score bid*10 and sets score -bid*10."""
    if round_number == TOTAL_ROUNDS and bid == 0:
        return 100 if tricks == 0 else -100
    return bid * 10 if tricks >= bid else -bid * 10


def round_bags(bid: int, tricks: int) -> int:
    return max(tricks - bid, 0)


def made_contract(round_number: int, bid: int, tricks: int) -> bool:
    if round_number == TOTAL_ROUNDS and bid == 0:
        return tricks == 0
    return tricks >= bid


def player_cells(state: dict, player_id: str) -> list[dict]:
    """Per-round display cells for one player, replaying rounds in order.
    Each cell: {roundNumber, bid, tricks, score, bags, penalty} — penalty is
    attributed to the round where the running bag count crosses the next
    multiple of bagLimit, and no threshold is charged twice."""
    bag_limit = state.get("bagLimit") or BAG_LIMIT
    bag_penalty = state.get("bagPenalty") or BAG_PENALTY
    cells = []
    running_bags = 0
    charged = 0
    for rnd in state["rounds"]:
        entry = rnd["entries"].get(player_id, {"bid": 0, "tricks": 0})
        n = rnd["roundNumber"]
        bid, tricks = entry["bid"], entry["tricks"]
        bags = round_bags(bid, tricks)
        running_bags += bags
        due = running_bags // bag_limit
        penalty = (due - charged) * bag_penalty
        charged = due
        cells.append({
            "roundNumber": n,
            "bid": bid,
            "tricks": tricks,
            "score": round_score(n, bid, tricks),
            "bags": bags,
            "penalty": penalty,
        })
    return cells


def totals(state: dict) -> dict:
    """playerId -> {raw, bags, penalty, total}, rebuilt by replay."""
    result = {}
    for p in state["players"]:
        cells = player_cells(state, p["id"])
        raw = sum(c["score"] for c in cells)
        bags = sum(c["bags"] for c in cells)
        penalty = sum(c["penalty"] for c in cells)
        result[p["id"]] = {
            "raw": raw,
            "bags": bags,
            "penalty": penalty,
            "total": raw - penalty,
        }
    return result


def compute_winner_ids(state: dict) -> list[str]:
    """Highest total wins; ties on top share the win."""
    t = totals(state)
    if not t:
        return []
    high = max(v["total"] for v in t.values())
    return [p["id"] for p in state["players"] if t[p["id"]]["total"] == high]


def leader_ids(state: dict) -> list[str]:
    """Leaders for display — none until totals diverge."""
    t = totals(state)
    values = [v["total"] for v in t.values()]
    if len(set(values)) <= 1:
        return []
    high = max(values)
    return [p["id"] for p in state["players"] if t[p["id"]]["total"] == high]


# ------------------------------------------------------------------ rounds

def current_round_number(state: dict) -> int:
    if state["editingRound"] is not None:
        return state["editingRound"]
    return len(state["rounds"]) + 1


def tricks_claimed_by_others(state: dict, player_id: str) -> int:
    return sum(e["tricks"] for pid, e in state["draft"].items() if pid != player_id)


def _settle(state: dict) -> dict:
    if len(state["rounds"]) >= TOTAL_ROUNDS:
        state["status"] = "ended"
        winners = compute_winner_ids(state)
        state["winnerId"] = winners[0] if winners else None
    else:
        state["status"] = "playing"
        state["winnerId"] = None
    return state


# ----------------------------------------------------------------- actions

def init(players: list[dict], *, bag_limit: int = BAG_LIMIT,
         bag_penalty: int = BAG_PENALTY) -> dict:
    state = empty_state()
    state.update(
        players=copy.deepcopy(players),
        draft=empty_draft(players),
        bagLimit=bag_limit,
        bagPenalty=bag_penalty,
    )
    return state


def set_bid(state: dict, player_id: str, bid) -> dict:
    n = current_round_number(state)
    state["draft"][player_id]["bid"] = _clamp(bid, 0, n)
    return state


def set_tricks(state: dict, player_id: str, tricks) -> dict:
    """Dynamic ceiling: own tricks can never push the table total past the
    cards dealt this round."""
    n = current_round_number(state)
    ceiling = n - tricks_claimed_by_others(state, player_id)
    state["draft"][player_id]["tricks"] = _clamp(tricks, 0, max(0, ceiling))
    return state


def tricks_balance(state: dict) -> bool:
    n = current_round_number(state)
    return sum(e["tricks"] for e in state["draft"].values()) == n


def save_round(state: dict) -> dict:
    """Commit the draft (append, or replace the round being edited). No-op
    unless tricks balance."""
    if not tricks_balance(state):
        return state
    n = current_round_number(state)
    committed = {"roundNumber": n, "entries": copy.deepcopy(state["draft"])}
    if state["editingRound"] is not None:
        for i, rnd in enumerate(state["rounds"]):
            if rnd["roundNumber"] == state["editingRound"]:
                state["rounds"][i] = committed
                break
        state["draft"] = state["stashedDraft"] or empty_draft(state["players"])
    else:
        state["rounds"].append(committed)
        state["draft"] = empty_draft(state["players"])
    state["editingRound"] = None
    state["stashedDraft"] = None
    return _settle(state)


def edit_round(state: dict, round_number: int) -> dict:
    """Load a saved round into the draft; stash the in-progress current-round
    draft so nothing typed so far is lost. Hopping between rounds mid-edit
    keeps the original stash."""
    target = next((r for r in state["rounds"] if r["roundNumber"] == round_number), None)
    if target is None:
        return state
    if state["editingRound"] is None:
        state["stashedDraft"] = copy.deepcopy(state["draft"])
    state["draft"] = copy.deepcopy(target["entries"])
    state["editingRound"] = round_number
    state["status"] = "playing"
    state["winnerId"] = None
    return state


def cancel_edit(state: dict) -> dict:
    if state["editingRound"] is None:
        return state
    state["draft"] = state["stashedDraft"] or empty_draft(state["players"])
    state["editingRound"] = None
    state["stashedDraft"] = None
    return _settle(state)


def undo_last_round(state: dict) -> dict:
    """Pop the last round and load its entries into the draft so they can be
    fixed and re-saved; clears any edit state."""
    if not state["rounds"]:
        return state
    last = state["rounds"].pop()
    state["draft"] = copy.deepcopy(last["entries"])
    state["editingRound"] = None
    state["stashedDraft"] = None
    state["status"] = "playing"
    state["winnerId"] = None
    return state


def end_game(state: dict) -> dict:
    state["status"] = "ended"
    winners = compute_winner_ids(state)
    state["winnerId"] = winners[0] if winners else None
    return state


def load(state: dict, backup: dict) -> dict:
    """Replace state with a validated backup; playing backups are re-settled so
    13 imported rounds end the game instead of stranding it on round 14."""
    new = copy.deepcopy(backup)
    if new["status"] != "ended":
        _settle(new)
    return new


def reset() -> dict:
    return empty_state()
