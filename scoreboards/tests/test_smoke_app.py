"""Smoke tests: each page script runs without raising (streamlit AppTest).

Note: AppTest runs one page as a bare script, so multipage-only affordances
(st.page_link back to Home) are exercised by seeding state so the pages render
their main play/stats views, as they would mid-session.
"""
from pathlib import Path

import lib.history as hist
import lib.least_count as lc
import lib.spades as sp
import pytest
from lib import storage
from lib.cards import seat_by_entry_order
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def isolated_storage(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)


def run_page(page):
    at = AppTest.from_file(str(ROOT / page), default_timeout=10)
    at.run()
    assert not at.exception, at.exception
    return at


def test_home_runs_clean():
    run_page("Home.py")


def test_least_count_setup_screen_then_start():
    at = run_page("pages/1_Least_Count.py")
    next(b for b in at.button if "Start" in b.label).click().run()
    assert not at.exception
    assert any("+ Round" in b.label for b in at.button)


def test_least_count_play_screen_with_rounds():
    state = lc.init(seat_by_entry_order(["Ana", "Bob", "Cal"]))
    lc.add_round(state, {p["id"]: v for p, v in zip(state["players"], [0, 5, 9], strict=True)},
                 state["players"][0]["id"])
    storage.save(storage.KEY_LEAST_COUNT, state)
    at = run_page("pages/1_Least_Count.py")
    # ledger rendered with the round and TOTAL row
    assert len(at.dataframe) == 1
    # undo works end-to-end
    next(b for b in at.button if b.label == "Undo").click().run()
    assert not at.exception


def test_least_count_winner_scene():
    state = lc.init(seat_by_entry_order(["Ana", "Bob"]))
    lc.add_round(state, {p["id"]: v for p, v in zip(state["players"], [0, 9], strict=True)})
    lc.end_game(state)
    storage.save(storage.KEY_LEAST_COUNT, state)
    at = run_page("pages/1_Least_Count.py")
    assert any("New game" in b.label for b in at.button)
    # New game archives to history and resets to setup
    next(b for b in at.button if "New game" in b.label).click().run()
    assert not at.exception
    entries = storage.load(storage.KEY_HISTORY)
    assert len(entries) == 1 and entries[0]["winnerNames"] == ["Ana"]


def test_spades_play_screen_save_round():
    state = sp.init(seat_by_entry_order(["Ana", "Bob"]))
    storage.save(storage.KEY_SPADES, state)
    at = run_page("pages/2_Spades.py")
    save = next(b for b in at.button if b.label == "Save round")
    assert save.disabled  # tricks don't balance yet
    won = [n for n in at.number_input if n.label == "Won"]
    won[0].set_value(1).run()
    assert not at.exception
    next(b for b in at.button if b.label == "Save round").click().run()
    assert not at.exception
    saved = storage.load(storage.KEY_SPADES)
    assert len(saved["rounds"]) == 1


def test_spades_setup_screen_then_start():
    at = run_page("pages/2_Spades.py")
    next(b for b in at.button if "Start" in b.label).click().run()
    assert not at.exception


def test_history_page_with_entries():
    entries = hist.add_entry([], hist.build_entry(
        "spades", [{"name": "Ana", "total": 120}, {"name": "Bob", "total": 80}],
        ["Ana"], 13))
    storage.save(storage.KEY_HISTORY, entries)
    at = run_page("pages/3_History.py")
    assert len(at.dataframe) == 1  # hall of fame table
