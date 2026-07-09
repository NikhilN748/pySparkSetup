"""Least Count — lowest total wins; players are eliminated over a cap (FEATURE.md §6)."""
import lib.export_game as ex
import lib.history as hist
import lib.import_game as im
import lib.least_count as lc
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
    render_cards_row,
    save_settings,
    setup_flow,
)

META = game_meta("least-count")
KEY = storage.KEY_LEAST_COUNT

st.set_page_config(page_title="Least Count", page_icon="♣", layout="wide")
inject_theme()

settings = load_settings()
cfg = settings["leastCount"]
state = load_game_state(KEY, lc.empty_state())


def commit():
    commit_game_state(KEY, state)


def names_by_id():
    return {p["id"]: p["name"] for p in state["players"]}


# ------------------------------------------------------------------ settings

def settings_panel():
    with st.expander("⚙️ Settings — Least Count"):
        st.caption("House rules apply when you start a new game — a running game keeps its rules.")
        c1, c2 = st.columns(2)

        def preset(label, key):
            values = HOUSE_RULE_PRESETS[key]
            idx = values.index(cfg[key]) if cfg[key] in values else 0
            cfg[key] = st.radio(label, values, horizontal=True, index=idx)

        with c1:
            preset("Elimination cap", "eliminationCap")
            preset("Danger from", "dangerBand")
            preset("Declare max", "declareMax")
            preset("Wrong declare penalty", "declarePenalty")
        with c2:
            cfg["entryMode"] = st.radio(
                "Round entry", ["declare", "manual"],
                format_func=lambda m: ("Declare least count — pick who declared, reveal the rest"
                                       if m == "declare" else
                                       "Manual entry — type each player's final score"),
                index=["declare", "manual"].index(cfg["entryMode"]))
            cfg["template"] = st.selectbox(
                "Card template", list(TEMPLATES), format_func=TEMPLATES.get,
                index=list(TEMPLATES).index(cfg["template"]))
            cc1, cc2, cc3 = st.columns(3)
            cfg["colors"]["low"] = cc1.color_picker("Leader", cfg["colors"]["low"])
            cfg["colors"]["high"] = cc2.color_picker("Highest", cfg["colors"]["high"])
            cfg["colors"]["out"] = cc3.color_picker("Out", cfg["colors"]["out"])
            cfg["uniqueNames"] = st.toggle("Require unique names", cfg["uniqueNames"])
            if st.button("Reset Least Count to defaults"):
                from ui_common import DEFAULT_SETTINGS
                settings["leastCount"] = {k: (dict(v) if isinstance(v, dict) else v)
                                          for k, v in DEFAULT_SETTINGS["leastCount"].items()}
                save_settings()
                st.rerun()
        save_settings()


# --------------------------------------------------------------- round entry

@st.dialog("Add round")
def round_entry_dialog():
    order = lc.round_play_order(state)
    round_no = len(state["rounds"]) + 1
    st.markdown(f'<div class="cgs-kicker">Round {round_no}</div>', unsafe_allow_html=True)

    if cfg["entryMode"] == "declare":
        st.write("**Who declared least count?**")
        st.caption(f"Their hand must be worth {state['declareMax']} or less.")
        declarer = st.radio(
            "Declarer", order, label_visibility="collapsed",
            format_func=lambda p: f"Seat {p['seatOrder']} · {p['name']}")
        st.write("**Hand counts** — declarer first, then play order.")
        counts = {}
        walk = [declarer] + [p for p in order if p["id"] != declarer["id"]]
        cols = st.columns(min(len(walk), 4))
        for i, p in enumerate(walk):
            cap = state["declareMax"] if p["id"] == declarer["id"] else lc.MAX_ROUND_SCORE
            with cols[i % len(cols)]:
                counts[p["id"]] = st.number_input(
                    f"{p['name']}" + (" (declarer)" if p["id"] == declarer["id"] else ""),
                    min_value=0, max_value=cap, value=0, step=1,
                    key=f"lc_count_{round_no}_{p['id']}")
        outcome = lc.compute_declare_round(counts, declarer["id"], state["declarePenalty"])
        verdict = "CORRECT" if outcome["correct"] else "WRONG"
        if outcome["correct"]:
            st.success(f"{declarer['name']} declared {counts[declarer['id']]} — {verdict}. "
                       f"They score 0; everyone else takes their own count.")
        else:
            zeros = [p["name"] for p in walk
                     if p["id"] != declarer["id"] and outcome["scores"][p["id"]] == 0]
            st.error(f"{declarer['name']} declared {counts[declarer['id']]} — {verdict}. "
                     f"They take +{state['declarePenalty']}; "
                     f"{' & '.join(zeros)} score{'s' if len(zeros) == 1 else ''} 0.")
        st.write(" · ".join(f"{p['name']} **{outcome['scores'][p['id']]}**" for p in walk))
        if st.button("Save round", type="primary"):
            lc.add_round(state, outcome["scores"], declarer["id"])
            commit()
            st.rerun()
    else:
        st.caption(f"{order[0]['name']} starts this round.")
        scores = {}
        cols = st.columns(min(len(order), 4))
        for i, p in enumerate(order):
            with cols[i % len(cols)]:
                scores[p["id"]] = st.number_input(
                    f"Seat {p['seatOrder']} · {p['name']}", min_value=0,
                    max_value=lc.MAX_ROUND_SCORE, value=0, step=1,
                    key=f"lc_score_{round_no}_{p['id']}")
        if st.button("Save round", type="primary"):
            if not any(v == 0 for v in scores.values()):
                st.error("One player must score 0 (the round's winner). Set the lowest to 0.")
            else:
                lc.add_round(state, scores)
                commit()
                st.rerun()


# --------------------------------------------------------------- winner scene

def winner_scene():
    winners = lc.compute_winner_ids(state)
    st_map = lc.standings(state)
    names = [n for n in (names_by_id()[w] for w in winners)]
    total = st_map[winners[0]]["total"] if winners else 0
    safe = [esc(n) for n in names]
    headline = (f"{safe[0]} holds the table" if len(safe) == 1
                else f"{' & '.join(safe)} share the table")
    st.markdown(
        f"""<div style="text-align:center;padding:2rem 0;">
          <div class="cgs-kicker">Hand over</div>
          <div style="font-size:3rem;">🏆</div>
          <h1 style="background:linear-gradient(90deg,{cfg['colors']['low']},#F2EAD6,{cfg['colors']['low']});
              -webkit-background-clip:text;background-clip:text;color:transparent;">{headline}</h1>
          <div class="cgs-kicker">{' & '.join(safe)} · {total}</div>
        </div>""",
        unsafe_allow_html=True)
    c1, c2, _ = st.columns([1, 1, 2])
    if c1.button("Review board"):
        st.session_state["lc_reviewing"] = True
        st.rerun()
    if c2.button("New game", type="primary"):
        if state["rounds"]:
            entries = hist.clean_entries(storage.load(storage.KEY_HISTORY, []))
            entry = hist.build_entry(
                lc.GAME_ID,
                [{"name": p["name"], "total": st_map[p["id"]]["total"]}
                 for p in state["players"]],
                names, len(state["rounds"]))
            storage.save(storage.KEY_HISTORY, hist.add_entry(entries, entry))
        commit_game_state(KEY, lc.reset())
        st.session_state.pop("lc_reviewing", None)
        st.rerun()


# --------------------------------------------------------------------- page

settings_panel()

if not state["players"]:
    players = setup_flow(META, cfg["uniqueNames"])
    if players:
        new = lc.init(players, elimination_cap=cfg["eliminationCap"],
                      danger_band=cfg["dangerBand"], declare_max=cfg["declareMax"],
                      declare_penalty=cfg["declarePenalty"])
        commit_game_state(KEY, new)
        st.rerun()
    st.stop()

st.markdown('<div class="cgs-kicker">Least Count</div>', unsafe_allow_html=True)
standings = lc.standings(state)
ids = names_by_id()

if state["status"] == "ended" and not st.session_state.get("lc_reviewing"):
    winner_scene()
    st.stop()

# Header row
h1, h2, h3, h4, h5 = st.columns([3, 1, 1, 1, 1])
with h1:
    st.title("♣ Least Count")
    leaders = [p for p in state["players"] if standings[p["id"]]["isLeader"]]
    if leaders:
        st.caption(" · ".join(f"🏆 {p['name']} · {standings[p['id']]['total']}"
                              for p in leaders))
playing = state["status"] == "playing"
if h2.button("+ Round", type="primary", disabled=not playing, width="stretch"):
    round_entry_dialog()
if h3.button("Undo", disabled=not state["rounds"] or not playing, width="stretch"):
    lc.undo_last_round(state)
    commit()
    st.rerun()
if playing and h4.button("End game", width="stretch"):
    lc.end_game(state)
    commit()
    st.session_state.pop("lc_reviewing", None)
    st.rerun()
if h5.button("Reset", help="Abandon this game and return to setup", width="stretch"):
    commit_game_state(KEY, lc.reset())
    st.session_state.pop("lc_reviewing", None)
    st.rerun()

# Player cards row
cards = []
for p in seating.by_seat(state["players"]):
    s = standings[p["id"]]
    if s["isEliminated"]:
        accent, pill = cfg["colors"]["out"], "Out"
    elif s["isLeader"]:
        accent, pill = cfg["colors"]["low"], "Leading ▾"
    elif s["isTrailing"]:
        accent, pill = cfg["colors"]["high"], "Highest ▴"
    else:
        accent, pill = None, "In play"
    stat = "⚠ danger" if s["isDanger"] and not s["isEliminated"] else ""
    cards.append(player_card(p["seatOrder"], p["name"], s["total"], pill, accent,
                             cfg["template"], out=s["isEliminated"], stat_line=stat))
render_cards_row(cards)
st.write("")

# Score-pad ledger: rows = rounds, columns = players (fixed seat order)
seated = seating.by_seat(state["players"])
if state["rounds"]:
    rows = []
    for rnd in state["rounds"]:
        row = {"Round": rnd["roundNumber"]}
        for p in seated:
            v = rnd["scores"].get(p["id"])
            cell = "·" if v is None else str(v)
            if rnd.get("declarerId") == p["id"]:
                cell = f"• {cell}"
            row[p["name"]] = cell
        rows.append(row)
    total_row = {"Round": "TOTAL"}
    for p in seated:
        total_row[p["name"]] = str(standings[p["id"]]["total"])
    rows.append(total_row)
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption("• marks the round's declarer.")
else:
    st.info("No rounds yet — hit **+ Round** after the first hand.")

# Cell editing
if state["rounds"] and playing:
    with st.expander("✏️ Fix a score"):
        e1, e2, e3, e4 = st.columns([1, 2, 1, 1])
        rn = e1.number_input("Round", 1, len(state["rounds"]), 1)
        target = next(r for r in state["rounds"] if r["roundNumber"] == rn)
        editable = [p for p in seated if target["scores"].get(p["id"]) is not None]
        pl = e2.selectbox("Player", editable, format_func=lambda p: p["name"])
        val = e3.number_input("Score", 0, lc.MAX_ROUND_SCORE,
                              int(target["scores"][pl["id"]]))
        if e4.button("Save fix"):
            lc.edit_cell(state, int(rn), pl["id"], val)
            commit()
            st.rerun()

export_menu(lc.GAME_ID, state, ex.least_count_csv(state) if state["rounds"] else None,
            lambda text: (lambda parsed, err:
                          err if err else commit_game_state(KEY, lc.load(state, parsed))
                          )(*im.parse_least_count(text)))

# Footer
if playing:
    order = lc.round_play_order(state)
    still_in = len(lc.active_players(state))
    starter = order[0]["name"] if order else "—"
    st.markdown(
        f'<div class="cgs-kicker">Round {len(state["rounds"]) + 1} starts with {esc(starter)} · '
        f'Out at {state["eliminationCap"] + 1}+ · last player in wins · {still_in} still in</div>',
        unsafe_allow_html=True)
elif st.session_state.get("lc_reviewing"):
    st.caption("Final board — start a New game from the winner screen (Reset also works).")
