import json

import lib.export_game as ex
import lib.import_game as im
import lib.least_count as lc
import lib.spades as sp
from lib.cards import seat_by_entry_order


def lc_state():
    s = lc.init(seat_by_entry_order(["Ana", "Bob", "Cal"]))
    lc.add_round(s, {s["players"][0]["id"]: 0, s["players"][1]["id"]: 5,
                     s["players"][2]["id"]: 9}, s["players"][0]["id"])
    return s


def sp_state():
    s = sp.init(seat_by_entry_order(["Ana", "Bob"]))
    s["rounds"].append({"roundNumber": 1, "entries": {
        s["players"][0]["id"]: {"bid": 1, "tricks": 1},
        s["players"][1]["id"]: {"bid": 0, "tricks": 0},
    }})
    return s


# ------------------------------------------------------------------- CSV

def test_csv_rfc4180_quoting_and_crlf():
    assert ex.csv_cell('he said "hi"') == '"he said ""hi"""'
    assert ex.csv_cell("a,b") == '"a,b"'
    assert ex.csv_cell("plain") == "plain"
    out = ex.csv_join([["a", "b"], ["c", "d"]])
    assert out == "a,b\r\nc,d\r\n"


def test_least_count_csv_grid_and_summary():
    out = ex.least_count_csv(lc_state())
    lines = out.split("\r\n")
    assert lines[0] == "Round,Ana,Bob,Cal,Declared by"
    assert lines[1] == "1,0,5,9,Ana"
    assert lines[2] == "TOTAL,0,5,9,"
    assert lines[3] == ""
    assert lines[4] == "Player,Total,Rounds played,Status"
    assert lines[5] == "Ana,0,1,Leader"


def test_least_count_csv_null_cells_render_dot():
    s = lc_state()
    s["rounds"][0]["scores"][s["players"][2]["id"]] = None
    out = ex.least_count_csv(s)
    assert "1,0,5,·,Ana" in out


def test_spades_csv_summary_and_detail():
    out = ex.spades_csv(sp_state())
    lines = out.split("\r\n")
    assert lines[0] == "Player,Raw score,Bags,Penalty,Total"
    assert lines[1] == "Ana,10,0,0,10"
    assert "Round,Player,Bid,Tricks,Score,Bags,Penalty" in lines
    assert "1,Ana,1,1,10,0,0" in lines


def test_filenames():
    from datetime import datetime
    now = datetime(2026, 7, 4, 15, 30)
    assert ex.export_filename("spades", "csv", now) == "spades-20260704-1530.csv"
    assert ex.backup_filename("least-count", now) == "least-count-backup-20260704-1530.json"


# ---------------------------------------------------------------- import

def test_import_round_trips_own_backup():
    s = lc_state()
    state, err = im.parse_least_count(ex.backup_json(s))
    assert err is None
    assert state["rounds"] == s["rounds"]

    s2 = sp_state()
    state2, err2 = im.parse_spades(ex.backup_json(s2))
    assert err2 is None
    assert state2["rounds"] == s2["rounds"]


def test_import_invalid_json():
    state, err = im.parse_least_count("{not json")
    assert state is None and err == im.ERR_NOT_JSON


def test_import_generic_failures():
    for text in ("[]", '{"players": []}', json.dumps({"players": "x", "rounds": [], "status": "playing"})):
        state, err = im.parse_least_count(text)
        assert state is None and err == im.ERR_GENERIC


def test_import_duplicate_ids_rejected():
    p = {"id": "x", "name": "A", "seatOrder": 1}
    text = json.dumps({"players": [p, dict(p)], "rounds": [], "status": "playing"})
    state, err = im.parse_least_count(text)
    assert err == im.ERR_GENERIC


def test_import_wrong_game_detection():
    lc_backup = ex.backup_json(lc_state())
    state, err = im.parse_spades(lc_backup)
    assert state is None and "Spades" in err

    sp_backup = ex.backup_json(sp_state())
    state, err = im.parse_least_count(sp_backup)
    assert state is None and "Least Count" in err


def test_import_broken_numerics_rejected():
    s = lc_state()
    s["rounds"][0]["scores"][s["players"][0]["id"]] = "twelve"
    state, err = im.parse_least_count(ex.backup_json(s))
    assert state is None and err == im.ERR_NUMBERS


def test_import_clamps_out_of_range():
    s = lc_state()
    s["rounds"][0]["scores"][s["players"][0]["id"]] = 400
    state, err = im.parse_least_count(ex.backup_json(s))
    assert err is None
    assert state["rounds"][0]["scores"][s["players"][0]["id"]] == 25

    s2 = sp_state()
    s2["rounds"][0]["entries"][s2["players"][0]["id"]]["tricks"] = 9
    state2, err2 = im.parse_spades(ex.backup_json(s2))
    assert err2 is None
    assert state2["rounds"][0]["entries"][s2["players"][0]["id"]]["tricks"] == 1


def test_import_drops_unknown_winner_and_editing_round():
    s = lc_state()
    s["winnerId"] = "ghost"
    state, err = im.parse_least_count(ex.backup_json(s))
    assert state["winnerId"] is None

    s2 = sp_state()
    s2["editingRound"] = 7
    state2, err2 = im.parse_spades(ex.backup_json(s2))
    assert state2["editingRound"] is None


def test_import_missing_house_rules_fall_back_to_defaults():
    s = lc_state()
    del s["eliminationCap"]
    state, err = im.parse_least_count(ex.backup_json(s))
    assert state["eliminationCap"] == lc.ELIMINATION_CAP


def test_import_rebuilds_draft_for_every_player():
    s2 = sp_state()
    s2["draft"] = {}
    state, err = im.parse_spades(ex.backup_json(s2))
    assert set(state["draft"]) == {p["id"] for p in s2["players"]}
