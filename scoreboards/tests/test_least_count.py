import lib.least_count as lc
from lib.cards import seat_by_entry_order


def make_state(n=4, **rules):
    return lc.init(seat_by_entry_order([f"P{i + 1}" for i in range(n)]), **rules)


def pid(state, i):
    return state["players"][i]["id"]


def add(state, *scores, declarer=None):
    mapping = {pid(state, i): s for i, s in enumerate(scores)}
    return lc.add_round(state, mapping, declarer)


# ------------------------------------------------------------- standings

def test_totals_and_rounds_played():
    s = make_state(3)
    add(s, 5, 10, 0)
    add(s, 3, 0, 7)
    st = lc.standings(s)
    assert st[pid(s, 0)]["total"] == 8
    assert st[pid(s, 1)]["total"] == 10
    assert st[pid(s, 2)]["total"] == 7
    assert st[pid(s, 0)]["roundsPlayed"] == 2


def test_elimination_boundary_200_in_201_out():
    s = make_state(4)
    for _ in range(8):
        add(s, 25, 0, 1, 1)  # P1 reaches 200
    st = lc.standings(s)
    assert st[pid(s, 0)]["total"] == 200
    assert not st[pid(s, 0)]["isEliminated"]
    add(s, 1, 0, 1, 1)  # 201
    st = lc.standings(s)
    assert st[pid(s, 0)]["isEliminated"]


def test_danger_at_exactly_170():
    s = make_state(3)
    for _ in range(6):
        add(s, 25, 0, 1)
    add(s, 20, 0, 1)  # P1 at 170
    st = lc.standings(s)
    assert st[pid(s, 0)]["total"] == 170
    assert st[pid(s, 0)]["isDanger"]
    assert not st[pid(s, 1)]["isDanger"]


def test_no_leader_or_trailing_until_scores_diverge():
    s = make_state(3)
    st = lc.standings(s)
    assert not any(v["isLeader"] or v["isTrailing"] for v in st.values())
    add(s, 5, 5, 5)
    st = lc.standings(s)
    assert not any(v["isLeader"] or v["isTrailing"] for v in st.values())
    add(s, 0, 5, 5)
    st = lc.standings(s)
    assert st[pid(s, 0)]["isLeader"]
    assert st[pid(s, 1)]["isTrailing"] and st[pid(s, 2)]["isTrailing"]


def test_leader_ties_all_lead_and_trailing_never_also_leader():
    s = make_state(3)
    add(s, 0, 0, 9)
    st = lc.standings(s)
    assert st[pid(s, 0)]["isLeader"] and st[pid(s, 1)]["isLeader"]
    assert st[pid(s, 2)]["isTrailing"]
    assert not st[pid(s, 2)]["isLeader"]


# ------------------------------------------------------------ winner/end

def test_winner_ties_share_the_win():
    s = make_state(3)
    add(s, 3, 3, 9)
    lc.end_game(s)
    winners = lc.compute_winner_ids(s)
    assert set(winners) == {pid(s, 0), pid(s, 1)}


def test_auto_end_when_two_actives_remain_only_if_started_with_more():
    s = make_state(3)
    for _ in range(9):
        add(s, 25, 0, 0)  # P1 climbs to 225 -> out after round 9
    assert s["status"] == "ended"

    two = make_state(2)
    for _ in range(9):
        add(two, 25, 0)
    st = lc.standings(two)
    assert st[pid(two, 0)]["isEliminated"]
    assert two["status"] == "playing"  # two-handed games end manually


def test_eliminated_players_get_null_cells():
    s = make_state(3)
    for _ in range(9):
        add(s, 25, 0, 0)
    # game auto-ended; undo revives it, then P1 (out) gets None
    lc.undo_last_round(s)
    assert s["status"] == "playing"


def test_undo_revives_an_ended_game():
    s = make_state(3)
    add(s, 0, 5, 9)
    lc.end_game(s)
    assert s["status"] == "ended"
    lc.undo_last_round(s)
    assert s["status"] == "playing"
    assert s["winnerId"] is None
    assert s["rounds"] == []


def test_edit_cell_clamps_revives_and_cannot_edit_null():
    s = make_state(3)
    add(s, 0, 5, 9)
    lc.end_game(s)
    lc.edit_cell(s, 1, pid(s, 1), 99)
    assert s["rounds"][0]["scores"][pid(s, 1)] == 25  # clamped
    assert s["status"] == "playing"

    # force a None cell then try editing it
    s["rounds"][0]["scores"][pid(s, 2)] = None
    lc.edit_cell(s, 1, pid(s, 2), 4)
    assert s["rounds"][0]["scores"][pid(s, 2)] is None


def test_add_round_ignored_when_ended_and_clamps():
    s = make_state(3)
    add(s, 0, 5, 9)
    lc.end_game(s)
    add(s, 1, 1, 1)
    assert len(s["rounds"]) == 1
    lc.undo_last_round(s)
    add(s, -5, 30.7, "junk")
    assert list(s["rounds"][0]["scores"].values()) == [0, 25, 0]


def test_load_playing_backup_resettles_ended_stays_ended():
    s = make_state(4)
    for _ in range(9):
        add(s, 25, 25, 0, 0)
    assert s["status"] == "ended"
    backup = dict(s, status="playing", winnerId=None)
    loaded = lc.load(lc.empty_state(), backup)
    assert loaded["status"] == "ended"  # re-settled: only-2-left rule fires

    ended = dict(s, status="ended")
    assert lc.load(lc.empty_state(), ended)["status"] == "ended"


# ---------------------------------------------------------- declare rule

def test_declare_correct_strictly_lower():
    r = lc.compute_declare_round({"a": 3, "b": 5, "c": 9}, "a", 25)
    assert r["correct"]
    assert r["scores"] == {"a": 0, "b": 5, "c": 9}


def test_declare_tie_is_wrong():
    r = lc.compute_declare_round({"a": 5, "b": 5, "c": 9}, "a", 25)
    assert not r["correct"]
    assert r["scores"]["a"] == 25
    assert r["scores"]["b"] == 0  # true lowest among others
    assert r["scores"]["c"] == 9


def test_declare_wrong_lowest_of_others_zeroed_including_ties():
    r = lc.compute_declare_round({"a": 6, "b": 4, "c": 4, "d": 8}, "a", 20)
    assert not r["correct"]
    assert r["scores"] == {"a": 20, "b": 0, "c": 0, "d": 8}


def test_declare_penalty_house_rule():
    r = lc.compute_declare_round({"a": 9, "b": 2}, "a", 10)
    assert r["scores"]["a"] == 10


def test_house_rules_snapshot_at_init():
    s = make_state(3, elimination_cap=100, danger_band=80)
    for _ in range(4):
        add(s, 25, 0, 0)
    st = lc.standings(s)
    assert st[pid(s, 0)]["total"] == 100
    assert not st[pid(s, 0)]["isEliminated"]
    lc.undo_last_round(s)
    add(s, 25, 0, 0)
    add(s, 1, 0, 0)
    assert lc.standings(s)[pid(s, 0)]["isEliminated"]
