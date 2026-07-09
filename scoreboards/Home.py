"""Card Game Scoreboards — TV-first scoreboards for live, in-person play.

Home page: registry-driven game picker (FEATURE.md §12).
Run with:  streamlit run scoreboards/Home.py
"""
import streamlit as st
from registry import GAMES
from ui_common import IVORY, PANEL, inject_theme

st.set_page_config(page_title="Card Game Scoreboards", page_icon="🃏", layout="wide")
inject_theme()

st.markdown('<div class="cgs-kicker">The table is set</div>', unsafe_allow_html=True)
st.title("Card Game Scoreboards")
st.markdown("Pick a game. The TV keeps score.")

cols = st.columns(len(GAMES))
for col, game in zip(cols, GAMES, strict=True):
    if not game["available"]:
        continue
    with col:
        st.markdown(
            f"""<div style="background:{PANEL};border:1px solid rgba(201,162,75,.3);
                 border-radius:14px;padding:1.2rem 1.4rem;margin-bottom:.6rem;">
              <div style="font-size:2.4rem;line-height:1;">{game['suit']}</div>
              <div class="cgs-display" style="font-size:1.5rem;font-weight:800;color:{IVORY};">
                {game['displayName']}</div>
              <div style="opacity:.8;">{game['tagline']}</div>
              <div class="cgs-kicker" style="margin-top:.5rem;">
                {game['minPlayers']}–{game['maxPlayers']} players</div>
            </div>""",
            unsafe_allow_html=True,
        )
        st.page_link(game["page"], label=f"Play {game['displayName']} →")

st.divider()
st.page_link("pages/3_History.py", label="📜 Table history & stats")
