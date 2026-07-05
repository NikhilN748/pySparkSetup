"""CSV / JSON export (FEATURE.md §10). RFC-4180 quoting, CRLF line endings."""
from __future__ import annotations

import json
from datetime import datetime

from . import least_count, spades


def csv_cell(value) -> str:
    s = str(value)
    if any(ch in s for ch in (",", '"', "\n", "\r")):
        return '"' + s.replace('"', '""') + '"'
    return s


def csv_join(rows: list[list]) -> str:
    return "\r\n".join(",".join(csv_cell(c) for c in row) for row in rows) + "\r\n"


def file_stamp(now: datetime | None = None) -> str:
    return (now or datetime.now()).strftime("%Y%m%d-%H%M")


def export_filename(game_id: str, ext: str, now: datetime | None = None) -> str:
    return f"{game_id}-{file_stamp(now)}.{ext}"


def backup_filename(game_id: str, now: datetime | None = None) -> str:
    return f"{game_id}-backup-{file_stamp(now)}.json"


def backup_json(state: dict) -> str:
    return json.dumps(state, indent=2, ensure_ascii=False)


def least_count_csv(state: dict) -> str:
    """Score grid (Round, names..., Declared by; '·' for null cells; TOTAL row),
    a blank line, then a standings summary."""
    players = sorted(state["players"], key=lambda p: p["seatOrder"])
    names = {p["id"]: p["name"] for p in state["players"]}
    st = least_count.standings(state)

    rows: list[list] = [["Round"] + [p["name"] for p in players] + ["Declared by"]]
    for rnd in state["rounds"]:
        cells = [rnd["scores"].get(p["id"]) for p in players]
        declared = names.get(rnd.get("declarerId"), "")
        rows.append([rnd["roundNumber"]]
                    + ["·" if c is None else c for c in cells]
                    + [declared])
    rows.append(["TOTAL"] + [st[p["id"]]["total"] for p in players] + [""])
    rows.append([])
    rows.append(["Player", "Total", "Rounds played", "Status"])
    for p in players:
        s = st[p["id"]]
        if s["isEliminated"]:
            status = "Out"
        elif s["isLeader"]:
            status = "Leader"
        elif s["isDanger"]:
            status = "Danger"
        else:
            status = "In"
        rows.append([p["name"], s["total"], s["roundsPlayed"], status])
    return csv_join(rows)


def spades_csv(state: dict) -> str:
    """Standings summary, a blank line, then long-format per-round detail."""
    players = sorted(state["players"], key=lambda p: p["seatOrder"])
    t = spades.totals(state)

    rows: list[list] = [["Player", "Raw score", "Bags", "Penalty", "Total"]]
    for p in players:
        v = t[p["id"]]
        rows.append([p["name"], v["raw"], v["bags"], v["penalty"], v["total"]])
    rows.append([])
    rows.append(["Round", "Player", "Bid", "Tricks", "Score", "Bags", "Penalty"])
    cells_by_player = {p["id"]: spades.player_cells(state, p["id"]) for p in players}
    for i, rnd in enumerate(state["rounds"]):
        for p in players:
            c = cells_by_player[p["id"]][i]
            rows.append([rnd["roundNumber"], p["name"], c["bid"], c["tricks"],
                         c["score"], c["bags"], c["penalty"]])
    return csv_join(rows)
