import lib.history as hist


def entry(game_id, players, winners):
    return hist.build_entry(game_id, players, winners, rounds_played=3)


def test_build_entry_shape():
    e = entry("spades", [{"name": "Ana", "total": 120}], ["Ana"])
    assert e["gameId"] == "spades"
    assert e["players"] == [{"name": "Ana", "total": 120}]
    assert e["winnerNames"] == ["Ana"]
    assert e["roundsPlayed"] == 3
    assert isinstance(e["id"], str) and isinstance(e["endedAt"], str)


def test_cap_at_200_entries_newest_first():
    entries = []
    for i in range(205):
        entries = hist.add_entry(entries, entry("spades", [{"name": f"p{i}", "total": i}], []))
    assert len(entries) == 200
    assert entries[0]["players"][0]["name"] == "p204"


def test_case_insensitive_merge_and_stats():
    entries = []
    # oldest first below; add_entry prepends so build in play order
    e1 = entry("least-count", [{"name": "ana", "total": 10}, {"name": "Bob", "total": 50}], ["ana"])
    e2 = entry("least-count", [{"name": "Ana", "total": 20}, {"name": "bob", "total": 40}], ["Ana"])
    entries = hist.add_entry(entries, e1)
    entries = hist.add_entry(entries, e2)
    rows = hist.hall_of_fame(entries)
    ana = next(r for r in rows if r["name"].lower() == "ana")
    assert ana["games"] == 2 and ana["wins"] == 2
    assert ana["avgTotal"] == 15
    assert ana["streak"] == 2
    assert rows[0]["name"].lower() == "ana"  # sorted by wins first


def test_streak_counts_back_from_most_recent_game():
    entries = []
    entries = hist.add_entry(entries, entry("spades", [{"name": "A", "total": 1}], ["A"]))
    entries = hist.add_entry(entries, entry("spades", [{"name": "A", "total": 1}], []))
    entries = hist.add_entry(entries, entry("spades", [{"name": "A", "total": 1}], ["A"]))
    rows = hist.hall_of_fame(entries)
    assert rows[0]["streak"] == 1  # loss in the middle breaks the run


def test_game_filter_and_clean_entries():
    e1 = entry("spades", [{"name": "A", "total": 1}], ["A"])
    e2 = entry("least-count", [{"name": "A", "total": 1}], [])
    rows = hist.hall_of_fame([e1, e2], "spades")
    assert rows[0]["games"] == 1
    assert hist.clean_entries([e1, "junk", {"id": 1}, None]) == [e1]
    assert hist.clean_entries("not a list") == []
