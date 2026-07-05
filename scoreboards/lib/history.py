"""Finished-game archive and stats (FEATURE.md §11).

Entries are stored newest first, capped at the most recent 200. Players are
matched case-insensitively across games; the display name is the first seen.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .cards import uid

HISTORY_CAP = 200


def build_entry(game_id: str, players: list[dict], winner_names: list[str],
                rounds_played: int) -> dict:
    """players: [{"name": str, "total": int}, ...] — ties share the win."""
    return {
        "id": uid(),
        "gameId": game_id,
        "endedAt": datetime.now(timezone.utc).isoformat(),
        "roundsPlayed": rounds_played,
        "players": [{"name": p["name"], "total": p["total"]} for p in players],
        "winnerNames": list(winner_names),
    }


def add_entry(entries: list[dict], entry: dict) -> list[dict]:
    return ([entry] + list(entries))[:HISTORY_CAP]


def valid_entry(entry) -> bool:
    try:
        return (
            isinstance(entry, dict)
            and isinstance(entry.get("id"), str)
            and isinstance(entry.get("gameId"), str)
            and isinstance(entry.get("endedAt"), str)
            and isinstance(entry.get("roundsPlayed"), (int, float))
            and isinstance(entry.get("players"), list)
            and all(isinstance(p, dict) and isinstance(p.get("name"), str)
                    and isinstance(p.get("total"), (int, float))
                    for p in entry["players"])
            and isinstance(entry.get("winnerNames"), list)
            and all(isinstance(w, str) for w in entry["winnerNames"])
        )
    except (TypeError, AttributeError):
        return False


def clean_entries(entries) -> list[dict]:
    if not isinstance(entries, list):
        return []
    return [e for e in entries if valid_entry(e)]


def hall_of_fame(entries: list[dict], game_filter: str | None = None) -> list[dict]:
    """Per-player leaderboard: games, wins, win rate, avg total, streak.
    Sorted by wins, then win rate, then games. Streak = consecutive wins
    counting back from that player's most recent game (entries newest first)."""
    if game_filter:
        entries = [e for e in entries if e["gameId"] == game_filter]
    stats: dict[str, dict] = {}
    for entry in entries:  # newest first
        winners = {w.lower() for w in entry["winnerNames"]}
        for p in entry["players"]:
            key = p["name"].lower()
            s = stats.setdefault(key, {
                "name": p["name"],  # first seen (newest) display name
                "games": 0, "wins": 0, "totalSum": 0, "_streakOpen": True, "streak": 0,
            })
            s["games"] += 1
            s["totalSum"] += p["total"]
            won = key in winners
            if won:
                s["wins"] += 1
            if s["_streakOpen"]:
                if won:
                    s["streak"] += 1
                else:
                    s["_streakOpen"] = False
    rows = []
    for s in stats.values():
        rows.append({
            "name": s["name"],
            "games": s["games"],
            "wins": s["wins"],
            "winRate": s["wins"] / s["games"] if s["games"] else 0.0,
            "avgTotal": s["totalSum"] / s["games"] if s["games"] else 0.0,
            "streak": s["streak"],
        })
    rows.sort(key=lambda r: (-r["wins"], -r["winRate"], -r["games"]))
    return rows
