"""Shared UI: design tokens, player cards, setup flow, settings, export/import.

The Parlor Score Pad design system (FEATURE.md §14) adapted to Streamlit:
warm espresso felt, ivory playing cards, brass chrome, Space Mono numerals.
"""
from __future__ import annotations

import copy
import html

import streamlit as st
from lib import storage
from lib.cards import seat_by_entry_order

# ------------------------------------------------------------ design tokens

FELT = "#1B1410"
PANEL = "#241B15"
IVORY = "#F2EAD6"
INK = "#0C0A08"
BRASS = "#C9A24B"
EMERALD = "#27C26A"
AMBER = "#E8A13A"
RED = "#D23B3B"

DEFAULT_SETTINGS = {
    "leastCount": {
        "template": "parlor",
        "colors": {"low": EMERALD, "high": RED, "out": INK},
        "eliminationCap": 200,
        "dangerBand": 170,
        "declareMax": 7,
        "declarePenalty": 25,
        "entryMode": "declare",
        "uniqueNames": False,
    },
    "spades": {
        "template": "parlor",
        "colors": {"leader": BRASS, "made": EMERALD, "set": RED},
        "bagLimit": 5,
        "bagPenalty": 50,
        "uniqueNames": False,
    },
}

HOUSE_RULE_PRESETS = {
    "eliminationCap": [100, 150, 200, 250],
    "dangerBand": [80, 130, 170, 220],
    "declareMax": [5, 7, 10],
    "declarePenalty": [10, 15, 20, 25],
    "bagLimit": [3, 5, 7, 10],
    "bagPenalty": [30, 50, 100],
}

TEMPLATES = {
    "parlor": "Parlor — rich gradient cards that float, glow, shine",
    "minimal": "Minimal — flat ivory editorial cards",
    "tactical": "Tactical — dark mono terminal cards",
}


def inject_theme() -> None:
    st.markdown(
        f"""<style>
        @import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;700;800&family=Space+Mono:wght@400;700&display=swap');
        .stApp {{
            background: radial-gradient(ellipse at 50% -10%, #2A1F17 0%, {FELT} 55%);
            color: {IVORY};
        }}
        h1, h2, h3, .cgs-display {{ font-family: 'Bricolage Grotesque', sans-serif; }}
        .cgs-kicker {{
            font-family: 'Space Mono', monospace; letter-spacing: .22em;
            text-transform: uppercase; font-size: .75rem; color: {BRASS};
        }}
        .cgs-card {{
            aspect-ratio: 3 / 4.2; max-width: 190px; width: 100%;
            border-radius: 12px; padding: .7rem .8rem; position: relative;
            display: flex; flex-direction: column; justify-content: space-between;
            font-family: 'Bricolage Grotesque', sans-serif;
            box-shadow: 0 10px 24px rgba(0,0,0,.45);
        }}
        .cgs-card .seat {{
            font-family: 'Space Mono', monospace; font-size: .65rem; opacity: .7;
        }}
        .cgs-card .name {{
            font-weight: 700; font-size: 1.05rem; white-space: nowrap;
            overflow: hidden; text-overflow: ellipsis;
        }}
        .cgs-card .total {{
            font-family: 'Space Mono', monospace; font-variant-numeric: tabular-nums;
            font-size: 2.6rem; font-weight: 700; line-height: 1; text-align: center;
        }}
        .cgs-card .pill {{
            font-family: 'Space Mono', monospace; font-size: .62rem;
            letter-spacing: .14em; text-transform: uppercase; text-align: center;
            border-radius: 999px; padding: .18rem .5rem;
        }}
        .cgs-card .stat {{
            font-family: 'Space Mono', monospace; font-size: .68rem;
            text-align: center; opacity: .85;
        }}
        .cgs-out-stamp {{
            position: absolute; top: 42%; left: 50%;
            transform: translate(-50%,-50%) rotate(-14deg);
            border: 2px solid {IVORY}; color: {IVORY}; padding: .1rem .6rem;
            font-family: 'Space Mono', monospace; letter-spacing: .3em;
        }}
        div[data-testid="stMetric"] {{ background: {PANEL}; border-radius: 10px; padding: .4rem .7rem; }}
        </style>""",
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------- settings

def load_settings() -> dict:
    if "settings" not in st.session_state:
        stored = storage.load(storage.KEY_SETTINGS)
        st.session_state.settings = storage.merge_over(DEFAULT_SETTINGS, stored)
    return st.session_state.settings


def save_settings() -> None:
    storage.save(storage.KEY_SETTINGS, st.session_state.settings)


# ----------------------------------------------------------- state mirrors

def load_game_state(storage_key: str, empty: dict) -> dict:
    """Session state mirrored to a JSON file; stored JSON is spread over the
    empty shape so older persisted states gain defaults for new fields."""
    slot = f"state::{storage_key}"
    if slot not in st.session_state:
        stored = storage.load(storage_key)
        state = copy.deepcopy(empty)
        if isinstance(stored, dict):
            state.update(stored)
        st.session_state[slot] = state
    return st.session_state[slot]


def commit_game_state(storage_key: str, state: dict) -> None:
    st.session_state[f"state::{storage_key}"] = state
    storage.save(storage_key, state)


# -------------------------------------------------------------- components

def esc(text) -> str:
    """Escape user-supplied text (player names come from free input and from
    imported backups) before it is interpolated into unsafe_allow_html HTML."""
    return html.escape(str(text), quote=True)


def player_card(seat: int, name: str, total, pill_text: str, accent: str | None,
                template: str, *, out: bool = False, stat_line: str = "",
                pill_fg: str = INK) -> str:
    """One standing playing card (FEATURE.md §9), as an HTML snippet."""
    name, pill_text, stat_line = esc(name), esc(pill_text), esc(stat_line)
    total = esc(total)
    if out and template != "minimal":
        return f"""
        <div class="cgs-card" style="background:repeating-linear-gradient(45deg,#7a1020,#7a1020 6px,#5c0b16 6px,#5c0b16 12px);color:{IVORY};">
          <div class="seat">{seat} / seat</div>
          <div class="cgs-out-stamp">OUT</div>
          <div>
            <div class="name" style="opacity:.55;">{name}</div>
            <div class="stat">{total}</div>
          </div>
        </div>"""

    if template == "tactical":
        bar = accent or "#3a332c"
        return f"""
        <div class="cgs-card" style="background:#12100d;color:{IVORY};border:1px solid #3a332c;border-radius:4px;">
          <div class="pill" style="background:{bar};color:{INK};border-radius:0;margin:-0.7rem -0.8rem 0;padding:.3rem;">{pill_text}</div>
          <div class="seat" style="font-family:'Space Mono',monospace;">S{seat}</div>
          <div class="name" style="font-family:'Space Mono',monospace;">{name}</div>
          <div class="total" style="color:{accent or IVORY};">{total}</div>
          <div class="stat">{stat_line}</div>
        </div>"""

    if template == "minimal":
        edge = accent or "transparent"
        opacity = "opacity:.6;" if out else ""
        return f"""
        <div class="cgs-card" style="background:{IVORY};color:{INK};border-top:5px solid {edge};{opacity}">
          <div class="seat">{seat} / seat</div>
          <div class="name">{name}</div>
          <div class="total" style="color:{accent or INK};">{total}</div>
          <div class="stat">{stat_line}</div>
          <div class="pill" style="color:{INK};border:1px solid rgba(12,10,8,.25);">{pill_text}</div>
        </div>"""

    # parlor
    if accent:
        bg = (f"linear-gradient(160deg,color-mix(in srgb,{accent} 35%,{IVORY}) 0%,"
              f"{accent} 55%,color-mix(in srgb,{accent} 55%,{INK}) 100%)")
        fg, ring = IVORY, "rgba(255,255,255,.35)"
        glow = f"box-shadow:0 0 22px color-mix(in srgb,{accent} 55%,transparent),0 10px 24px rgba(0,0,0,.45);"
    else:
        bg = f"linear-gradient(160deg,#FBF5E4 0%,{IVORY} 60%,#E4D9BE 100%)"
        fg, ring, glow = INK, "rgba(12,10,8,.18)", ""
    return f"""
    <div class="cgs-card" style="background:{bg};color:{fg};outline:1px solid {ring};outline-offset:-6px;{glow}">
      <div class="seat">{seat} / seat</div>
      <div class="name">{name}</div>
      <div class="total">{total}</div>
      <div class="stat">{stat_line}</div>
      <div class="pill" style="background:rgba(0,0,0,.14);color:{fg};">{pill_text}</div>
    </div>"""


def render_cards_row(cards_html: list[str]) -> None:
    st.markdown(
        '<div style="display:flex;gap:14px;flex-wrap:wrap;align-items:stretch;">'
        + "".join(cards_html) + "</div>",
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------- setup flow

def setup_flow(meta: dict, unique_names: bool) -> list[dict] | None:
    """Two-step TV-legible setup (§5): player count, then names in seating
    order. Returns seated players once Start is pressed, else None."""
    st.markdown('<div class="cgs-kicker">New game</div>', unsafe_allow_html=True)
    st.title(f"{meta['suit']} {meta['displayName']}")
    st.caption("Enter players in seating order — whoever deals first goes first.")

    count = st.number_input(
        "How many players?", min_value=meta["minPlayers"], max_value=meta["maxPlayers"],
        value=meta["defaultPlayers"], step=1, key=f"setup_count_{meta['id']}",
    )

    names: list[str] = []
    problem = None
    cols = st.columns(min(int(count), 4))
    for i in range(int(count)):
        with cols[i % len(cols)]:
            label = f"Player {i + 1}" + (" · deals first" if i == 0 else "")
            raw = st.text_input(label, key=f"setup_name_{meta['id']}_{i}",
                                max_chars=16, placeholder=f"Player {i + 1}")
            name = raw.strip() or f"Player {i + 1}"
            if unique_names and name.lower() in [n.lower() for n in names]:
                problem = "That name is already taken."
            names.append(name)

    if problem:
        st.error(problem)
    if st.button(f"Start {meta['displayName']}", type="primary",
                 disabled=problem is not None, key=f"setup_start_{meta['id']}"):
        return seat_by_entry_order(names)
    return None


# ----------------------------------------------------------- export/import

def export_menu(game_id: str, state: dict, csv_text: str | None,
                on_import) -> None:
    """Download CSV / Backup JSON / Import backup (§10). ``on_import`` is
    called with the uploaded file's text and must return an error string or
    None (having applied the state)."""
    from lib import export_game as ex

    has_rounds = bool(state["rounds"])
    with st.expander("⬇️ Export / import"):
        c1, c2 = st.columns(2)
        with c1:
            st.download_button(
                "Download CSV", csv_text or "", ex.export_filename(game_id, "csv"),
                "text/csv", disabled=not has_rounds, width="stretch",
                help="Score grid for spreadsheets",
            )
        with c2:
            st.download_button(
                "Backup JSON", ex.backup_json(state), ex.backup_filename(game_id),
                "application/json", disabled=not has_rounds, width="stretch",
                help="Full game — keep or re-import later",
            )
        # Import flow: the uploader keeps its file across reruns, so
        # `imported_{game_id}` remembers the file_id that was already applied —
        # otherwise every rerun would re-import (and clobber) the fresh state.
        # When a live game exists, the import waits for the confirm button;
        # each click of that button re-runs this block with ok=True once.
        uploaded = st.file_uploader("Import backup…", type=["json"],
                                    key=f"import_{game_id}")
        if uploaded is not None:
            in_progress = has_rounds and state["status"] == "playing"
            ok = True
            if in_progress:
                st.warning("Importing a backup replaces the current game. Continue?")
                ok = st.button("Yes, replace the current game",
                               key=f"import_confirm_{game_id}")
            if ok and st.session_state.get(f"imported_{game_id}") != uploaded.file_id:
                error = on_import(uploaded.getvalue().decode("utf-8"))
                if error:
                    st.error(error)
                else:
                    st.session_state[f"imported_{game_id}"] = uploaded.file_id
                    st.rerun()
