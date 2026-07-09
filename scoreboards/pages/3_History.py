"""Table history & stats (FEATURE.md §11): hall of fame + recent games."""
from datetime import datetime

import lib.history as hist
import pandas as pd
import streamlit as st
from lib import storage
from registry import GAMES
from ui_common import esc, inject_theme

st.set_page_config(page_title="Table history", page_icon="📜", layout="wide")
inject_theme()

st.markdown('<div class="cgs-kicker">The record book</div>', unsafe_allow_html=True)
st.title("📜 Table history & stats")

entries = hist.clean_entries(storage.load(storage.KEY_HISTORY, []))

game_names = {g["id"]: f"{g['suit']} {g['displayName']}" for g in GAMES}
options = ["All games"] + [game_names[g["id"]] for g in GAMES]
choice = st.radio("Filter", options, horizontal=True, label_visibility="collapsed")
game_filter = next((g["id"] for g in GAMES if game_names[g["id"]] == choice), None)

filtered = [e for e in entries if game_filter is None or e["gameId"] == game_filter]

if not filtered:
    st.info("No finished games yet. Finish a game and tap **New game** on the "
            "winner screen to archive it here.")
    st.page_link("Home.py", label="Pick a game →")
    st.stop()

left, right = st.columns(2)

with left:
    st.subheader("Hall of fame")
    rows = hist.hall_of_fame(entries, game_filter)
    table = []
    for i, r in enumerate(rows):
        streak = f"🔥 {r['streak']}" if r["streak"] > 1 else (str(r["streak"]) if r["streak"] else "—")
        name = ("🏆 " if i == 0 and r["wins"] > 0 else "") + r["name"]
        table.append({
            "Player": name,
            "Games": r["games"],
            "Wins": r["wins"],
            "Win %": f"{r['winRate'] * 100:.0f}%",
            "Avg total": f"{r['avgTotal']:.0f}",
            "Streak": streak,
        })
    st.dataframe(pd.DataFrame(table), hide_index=True, width="stretch")

with right:
    st.subheader("Recent games")
    for e in filtered[:30]:
        try:
            when = datetime.fromisoformat(e["endedAt"]).astimezone().strftime("%b %d · %H:%M")
        except ValueError:
            when = e["endedAt"]
        winners = {w.lower() for w in e["winnerNames"]}
        players = " · ".join(
            (f"🏆 {esc(p['name'])} {p['total']}" if p["name"].lower() in winners
             else f"{esc(p['name'])} {p['total']}")
            for p in e["players"])
        st.markdown(
            f"**{game_names.get(e['gameId'], e['gameId'])}** — {when} · "
            f"{e['roundsPlayed']} rounds<br/>{players}",
            unsafe_allow_html=True)

st.divider()
if st.session_state.get("confirm_clear"):
    st.warning("Really erase all history?")
    c1, c2, _ = st.columns([1, 1, 4])
    if c1.button("Erase it"):
        storage.save(storage.KEY_HISTORY, [])
        st.session_state.pop("confirm_clear")
        st.rerun()
    if c2.button("Keep it"):
        st.session_state.pop("confirm_clear")
        st.rerun()
elif st.button("Clear history"):
    st.session_state["confirm_clear"] = True
    st.rerun()
