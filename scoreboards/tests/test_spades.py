import lib.spades as sp
from lib.cards import seat_by_entry_order


def make_state(n=3, **rules):
    return sp.init(seat_by_entry_order([f"P{i + 1}" for i in range(n)]), **rules)


def pid(state, i):
    return state["players"][i]["id"]


def commit(state, round_number, *entries):
    """entries: (bid, tricks) per player, committed directly (bypasses draft)."""
    state["rounds"].append({
        "roundNumber": round_number,
        "entries": {pid(state, i): {"bid": b, "tricks": t}
                    for i, (b, t) in enumerate(entries)},
    })


# ----------------------------------------------------------------- scores

def test_round_score_table():
    assert sp.round_score(5, 3, 3) == 30
    assert sp.round_score(5, 3, 5) == 30   # overtricks don't add
    assert sp.round_score(5, 3, 2) == -30
    assert sp.round_score(12, 0, 4) == 0   # nil rounds 1-12 scores 0
    assert sp.round_score(13, 0, 0) == 100
    assert sp.round_score(13, 0, 1) == -100
    assert sp.round_score(13, 5, 5) == 50


def test_bags_and_made_contract():
    assert sp.round_bags(3, 5) == 2
    assert sp.round_bags(3, 2) == 0
    assert sp.made_contract(5, 3, 4)
    assert not sp.made_contract(5, 3, 2)
    assert sp.made_contract(13, 0, 0)
    assert not sp.made_contract(13, 0, 2)


def test_bag_penalty_threshold_charged_once_at_crossing_round():
    s = make_state(2)
    commit(s, 3, (1, 3), (1, 0))   # P1: +2 bags
    commit(s, 4, (1, 3), (3, 1))   # P1: +2 bags (4 total)
    commit(s, 5, (1, 2), (4, 3))   # P1: +1 bag -> crosses 5
    cells = sp.player_cells(s, pid(s, 0))
    assert [c["penalty"] for c in cells] == [0, 0, 50]
    commit(s, 6, (1, 6), (5, 0))   # +5 bags -> crosses 10
    cells = sp.player_cells(s, pid(s, 0))
    assert cells[3]["penalty"] == 50
    t = sp.totals(s)
    assert t[pid(s, 0)]["penalty"] == 100
    assert t[pid(s, 0)]["bags"] == 10


def test_totals_replay_after_edit():
    s = make_state(2)
    commit(s, 5, (2, 4), (1, 1))
    commit(s, 6, (2, 5), (1, 1))
    before = sp.totals(s)[pid(s, 0)]
    assert before["bags"] == 5 and before["penalty"] == 50
    # edit round 1 so the bags never accumulate
    s["rounds"][0]["entries"][pid(s, 0)] = {"bid": 4, "tricks": 4}
    after = sp.totals(s)[pid(s, 0)]
    assert after["bags"] == 3 and after["penalty"] == 0


def test_winner_highest_total_ties_share():
    s = make_state(3)
    commit(s, 3, (1, 1), (1, 1), (1, 1))
    assert set(sp.compute_winner_ids(s)) == {pid(s, 0), pid(s, 1), pid(s, 2)}
    assert sp.leader_ids(s) == []  # no leader until totals diverge
    commit(s, 4, (2, 2), (2, 2), (0, 0))
    assert set(sp.compute_winner_ids(s)) == {pid(s, 0), pid(s, 1)}
    assert set(sp.leader_ids(s)) == {pid(s, 0), pid(s, 1)}


def test_bag_limit_house_rule():
    s = make_state(2, bag_limit=3, bag_penalty=30)
    commit(s, 4, (1, 4), (3, 0))  # P1 3 bags -> crosses at limit 3
    cells = sp.player_cells(s, pid(s, 0))
    assert cells[0]["penalty"] == 30


# ---------------------------------------------------------------- reducer

def test_set_bid_clamps_to_round_number():
    s = make_state(2)
    sp.set_bid(s, pid(s, 0), 9)
    assert s["draft"][pid(s, 0)]["bid"] == 1  # round 1
    sp.set_bid(s, pid(s, 0), -2)
    assert s["draft"][pid(s, 0)]["bid"] == 0


def test_set_tricks_dynamic_ceiling():
    s = make_state(3)
    commit(s, 1, (0, 0), (0, 1), (0, 0))
    commit(s, 2, (0, 0), (0, 2), (0, 0))
    # round 3: others claim 2, so P1 can take at most 1
    sp.set_tricks(s, pid(s, 1), 2)
    sp.set_tricks(s, pid(s, 2), 0)
    sp.set_tricks(s, pid(s, 0), 3)
    assert s["draft"][pid(s, 0)]["tricks"] == 1


def test_save_round_gated_on_tricks_balance():
    s = make_state(2)
    sp.set_bid(s, pid(s, 0), 1)
    assert not sp.tricks_balance(s)
    sp.save_round(s)
    assert s["rounds"] == []
    sp.set_tricks(s, pid(s, 0), 1)
    assert sp.tricks_balance(s)
    sp.save_round(s)
    assert len(s["rounds"]) == 1
    assert all(e == {"bid": 0, "tricks": 0} for e in s["draft"].values())


def test_edit_stash_and_cancel_flow():
    s = make_state(2)
    commit(s, 1, (1, 1), (0, 0))
    commit(s, 2, (1, 1), (1, 1))
    # start typing round 3
    sp.set_bid(s, pid(s, 0), 2)
    sp.edit_round(s, 1)
    assert s["editingRound"] == 1
    assert s["draft"][pid(s, 0)] == {"bid": 1, "tricks": 1}
    assert s["stashedDraft"][pid(s, 0)]["bid"] == 2
    # hop to another round mid-edit: original stash kept
    sp.edit_round(s, 2)
    assert s["stashedDraft"][pid(s, 0)]["bid"] == 2
    sp.cancel_edit(s)
    assert s["editingRound"] is None
    assert s["draft"][pid(s, 0)]["bid"] == 2  # restored


def test_save_during_edit_replaces_round_and_restores_stash():
    s = make_state(2)
    commit(s, 1, (1, 1), (0, 0))
    sp.set_bid(s, pid(s, 0), 2)  # draft for round 2
    sp.edit_round(s, 1)
    sp.set_bid(s, pid(s, 0), 0)
    sp.set_tricks(s, pid(s, 0), 0)
    sp.set_tricks(s, pid(s, 1), 1)
    sp.save_round(s)
    assert s["rounds"][0]["entries"][pid(s, 0)] == {"bid": 0, "tricks": 0}
    assert s["draft"][pid(s, 0)]["bid"] == 2  # stash restored
    assert s["editingRound"] is None


def test_edit_clears_ended_and_cancel_restores_it():
    s = make_state(2)
    for n in range(1, 14):
        commit(s, n, (0, n), (0, 0))
    sp._settle(s)
    assert s["status"] == "ended"
    sp.edit_round(s, 13)
    assert s["status"] == "playing"
    sp.cancel_edit(s)
    assert s["status"] == "ended"


def test_undo_loads_entries_into_draft_and_returns_playing():
    s = make_state(2)
    for n in range(1, 14):
        commit(s, n, (1, min(n, 1)), (0, n - min(n, 1)))
    sp._settle(s)
    assert s["status"] == "ended"
    sp.undo_last_round(s)
    assert s["status"] == "playing"
    assert len(s["rounds"]) == 12
    assert s["draft"][pid(s, 0)]["bid"] == 1


def test_load_resettles_playing_backup_with_13_rounds():
    s = make_state(2)
    for n in range(1, 14):
        commit(s, n, (0, n), (0, 0))
    backup = dict(s, status="playing", winnerId=None)
    loaded = sp.load(sp.empty_state(), backup)
    assert loaded["status"] == "ended"
    assert loaded["winnerId"] is not None
