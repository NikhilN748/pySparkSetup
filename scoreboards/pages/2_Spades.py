"""Spades — 13-round bid/trick scoreboard; highest total wins (FEATURE.md §7)."""
import lib.export_game as ex
import lib.history as hist
import lib.import_game as im
import lib.spades as sp
import pandas as pd
import streamlit as st
from lib import seating, storage
from registry import game_meta
from ui_common import (
    HOUSE_RULE_PRESETS,
    TEMPLATES,
    commit_game_state,
    esc,
    export_menu,
    inject_theme,
    load_game_state,
    load_settings,
    player_card,
    save_settings,
    setup_flow,
)

META = game_meta("spades")
KEY = storage.KEY_SPADES

st.set_page_config(page_title="Spades", page_icon="♠", layout="wide")
inject_theme()

settings = load_settings()
cfg = settings["spades"]
state = load_game_state(KEY, sp.empty_state())


def commit():
    commit_game_state(KEY, state)


# ------------------------------------------------------------------ settings

def settings_panel():
    with st.expander("⚙️ Settings — Spades"):
        st.caption("House rules apply when you start a new game — a running game keeps its rules.")
        c1, c2 = st.columns(2)
        with c1:
            limits = HOUSE_RULE_PRESETS["bagLimit"]
            cfg["bagLimit"] = st.radio(
                "Bag limit", limits, horizontal=True,
                index=limits.index(cfg["bagLimit"]) if cfg["bagLimit"] in limits else 1)
            penalties = HOUSE_RULE_PRESETS["bagPenalty"]
            cfg["bagPenalty"] = st.radio(
                "Bag penalty", penalties, horizontal=True,
                index=penalties.index(cfg["bagPenalty"]) if cfg["bagPenalty"] in penalties else 1)
            cfg["uniqueNames"] = st.toggle("Require unique names", cfg["uniqueNames"])
        with c2:
            cfg["template"] = st.selectbox(
                "Card template", list(TEMPLATES), format_func=TEMPLATES.get,
                index=list(TEMPLATES).index(cfg["template"]))
            cc1, cc2, cc3 = st.columns(3)
            cfg["colors"]["leader"] = cc1.color_picker("Leader", cfg["colors"]["leader"])
            cfg["colors"]["made"] = cc2.color_picker("Made", cfg["colors"]["made"])
            cfg["colors"]["set"] = cc3.color_picker("Set", cfg["colors"]["set"])
            if st.button("Reset Spades to defaults"):
                from ui_common import DEFAULT_SETTINGS
                settings["spades"] = {k: (dict(v) if isinstance(v, dict) else v)
                                      for k, v in DEFAULT_SETTINGS["spades"].items()}
                save_settings()
                st.rerun()
        save_settings()


# --------------------------------------------------------------- winner scene

def winner_scene():
    totals = sp.totals(state)
    winners = sp.compute_winner_ids(state)
    names = [p["name"] for p in state["players"] if p["id"] in winners]
    total = totals[winners[0]]["total"] if winners else 0
    safe = [esc(n) for n in names]
    headline = (f"{safe[0]} holds the table" if len(safe) == 1
                else f"{' & '.join(safe)} share the table")
    st.markdown(
        f"""<div style="text-align:center;padding:2rem 0;">
          <div class="cgs-kicker">Hand over</div>
          <div style="font-size:3rem;">🏆</div>
          <h1 style="background:linear-gradient(90deg,{cfg['colors']['leader']},#F2EAD6,{cfg['colors']['leader']});
              -webkit-background-clip:text;background-clip:text;color:transparent;">{headline}</h1>
          <div class="cgs-kicker">{' & '.join(safe)} · {total}</div>
        </div>""",
        unsafe_allow_html=True)
    c1, c2, _ = st.columns([1, 1, 2])
    if c1.button("Review board"):
        st.session_state["sp_reviewing"] = True
        st.rerun()
    if c2.button("New game", type="primary"):
        if state["rounds"]:
            entries = hist.clean_entries(storage.load(storage.KEY_HISTORY, []))
            entry = hist.build_entry(
                sp.GAME_ID,
                [{"name": p["name"], "total": totals[p["id"]]["total"]}
                 for p in state["players"]],
                names, len(state["rounds"]))
            storage.save(storage.KEY_HISTORY, hist.add_entry(entries, entry))
        commit_game_state(KEY, sp.reset())
        st.session_state.pop("sp_reviewing", None)
        st.rerun()


# --------------------------------------------------------------------- page

settings_panel()

if not state["players"]:
    players = setup_flow(META, cfg["uniqueNames"])
    if players:
        new = sp.init(players, bag_limit=cfg["bagLimit"], bag_penalty=cfg["bagPenalty"])
        commit_game_state(KEY, new)
        st.rerun()
    st.stop()

if state["status"] == "ended" and not st.session_state.get("sp_reviewing"):
    winner_scene()
    st.stop()

totals = sp.totals(state)
leaders = set(sp.leader_ids(state))
n = sp.current_round_number(state)
playing = state["status"] == "playing"
editing = state["editingRound"] is not None

# Header
h1, h2, h3, h4, h5 = st.columns([3, 1, 1, 1, 1])
with h1:
    st.title("♠ Spades")
    chip = "Final" if state["status"] == "ended" else f"Round {n} / {sp.TOTAL_ROUNDS} · {n} cards"
    if editing:
        chip += f" · ✏️ Editing round {state['editingRound']}"
    st.caption(chip)
balanced = sp.tricks_balance(state)
save_label = "Update round" if editing else "Save round"
if playing and h2.button(save_label, type="primary", disabled=not balanced, width="stretch"):
    sp.save_round(state)
    commit()
    st.rerun()
if editing and h3.button("✕ Cancel edit", width="stretch"):
    sp.cancel_edit(state)
    commit()
    st.rerun()
elif not editing and h3.button("Undo", disabled=not state["rounds"], width="stretch"):
    sp.undo_last_round(state)
    commit()
    st.rerun()
if playing and h4.button("End game", width="stretch"):
    sp.end_game(state)
    commit()
    st.session_state.pop("sp_reviewing", None)
    st.rerun()
if h5.button("Reset", help="Abandon this game and return to setup", width="stretch"):
    commit_game_state(KEY, sp.reset())
    st.session_state.pop("sp_reviewing", None)
    st.rerun()

# Player cards + inline bid/won steppers
seated = seating.by_seat(state["players"])
card_cols = st.columns(len(seated))
for col, p in zip(card_cols, seated, strict=True):
    pid = p["id"]
    t = totals[pid]
    accent = cfg["colors"]["leader"] if pid in leaders else None
    pill = "Leader" if pid in leaders else "At the table"
    stat = f"Bags {t['bags']}" + (f" · Pen −{t['penalty']}" if t["penalty"] else "")
    entry = state["draft"].get(pid, {"bid": 0, "tricks": 0})
    if entry["bid"] or entry["tricks"]:
        made = sp.made_contract(n, entry["bid"], entry["tricks"])
        pill = (f"✓ made · {entry['bid']}/{entry['tricks']}" if made
                else f"✗ set · {entry['bid']}/{entry['tricks']}")
        accent = accent or (cfg["colors"]["made"] if made else cfg["colors"]["set"])
    with col:
        st.markdown(player_card(p["seatOrder"], p["name"], t["total"], pill, accent,
                                cfg["template"], stat_line=stat),
                    unsafe_allow_html=True)
        if playing:
            bid = st.number_input("Bid", 0, n, entry["bid"], key=f"sp_bid_{pid}_{n}_{editing}")
            if bid != entry["bid"]:
                sp.set_bid(state, pid, bid)
                commit()
                st.rerun()
            ceiling = max(0, n - sp.tricks_claimed_by_others(state, pid))
            tricks = st.number_input("Won", 0, ceiling, min(entry["tricks"], ceiling),
                                     key=f"sp_won_{pid}_{n}_{editing}")
            if tricks != entry["tricks"]:
                sp.set_tricks(state, pid, tricks)
                commit()
                st.rerun()

st.write("")

# Round grid: one row per player, one column per saved round
if state["rounds"]:
    rows = []
    for p in seated:
        cells = sp.player_cells(state, p["id"])
        row = {"Player": ("🏆 " if p["id"] in leaders else "") + p["name"]}
        for c in cells:
            text = f"{c['score']:+d}" if c["score"] else "0"
            if c["bags"] or c["penalty"]:
                extra = f"Bags {c['bags']}" if c["bags"] else ""
                if c["penalty"]:
                    extra += f" −{c['penalty']}"
                text += f"  ({extra.strip()})"
            row[f"R{c['roundNumber']}"] = text
        row["Total"] = totals[p["id"]]["total"]
        rows.append(row)
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    if playing:
        edit_cols = st.columns([2, 5])
        target = edit_cols[0].selectbox(
            "Edit a saved round", [r["roundNumber"] for r in state["rounds"]],
            format_func=lambda r: f"Round {r}")
        if edit_cols[0].button("✏️ Edit this round"):
            sp.edit_round(state, int(target))
            commit()
            st.rerun()
else:
    st.info("No rounds saved yet — enter bids, play the hand, fill tricks won, then **Save round**.")

export_menu(sp.GAME_ID, state, ex.spades_csv(state) if state["rounds"] else None,
            lambda text: (lambda parsed, err:
                          err if err else commit_game_state(KEY, sp.load(state, parsed))
                          )(*im.parse_spades(text)))

# Footer: validation summary + who bids first
if playing:
    tricks_sum = sum(e["tricks"] for e in state["draft"].values())
    bid_sum = sum(e["bid"] for e in state["draft"].values())
    if balanced:
        tricks_msg = f"Tricks won {tricks_sum} / {n} ✓"
    else:
        tricks_msg = f"Tricks won {tricks_sum} / {n} — needs {n} to save (every trick is taken)"
    if bid_sum < n:
        bid_msg = f"Bids {bid_sum} · under {n} — bags ahead"
    elif bid_sum > n:
        bid_msg = f"Bids {bid_sum} · over {n} — someone gets set"
    else:
        bid_msg = f"Bids {bid_sum}"
    starter = seating.seat_rotation(state["players"], n)
    starter_name = starter[0]["name"] if starter else "—"
    (st.markdown if balanced else st.warning)(
        f"{tricks_msg} · {bid_msg} · {starter_name} bids first")
elif st.session_state.get("sp_reviewing"):
    st.caption("Final board — start a New game from the winner screen (Reset also works).")
