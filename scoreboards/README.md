# Card Game Scoreboards (Streamlit)

TV-first scoreboards for live, in-person play — a Streamlit port of the app
specified in [`../FEATURE.md`](../FEATURE.md). One device drives the score; the
screen is cast to a TV everyone reads from. Local-first: state is mirrored to
JSON files so a refresh (or server restart) never loses a game.

Two games, end to end:

- **♣ Least Count** (2–8 players) — lowest total wins; players are eliminated
  over a cap. Declare or manual round entry, danger band, auto-end when two
  players remain.
- **♠ Spades** (2–10 players) — 13-round bid/trick scoreboard with bags, bag
  penalties, round-13 nil (±100), round editing with draft stashing.

Shared: game registry, table history & hall of fame (win streaks,
case-insensitive player matching, capped at 200 games), per-game settings
(house-rule presets, card templates, status colors), RFC-4180 CSV export,
JSON backup, and defensively validated backup import.

## Run

```bash
pip install -r requirements.txt
streamlit run Home.py
```

## Test

All scoring/derivation lives in pure modules under `lib/` — totals, leaders,
eliminations and winners are always recomputed from the saved rounds, never
stored — with a pytest suite covering FEATURE.md §18:

```bash
pip install -r requirements-dev.txt
python -m pytest tests
```

## Layout

```
Home.py              # game picker (registry-driven)
registry.py          # single source of truth for available games
ui_common.py         # design tokens, player cards, setup flow, export/import UI
pages/
  1_Least_Count.py
  2_Spades.py
  3_History.py       # hall of fame + recent games
lib/
  cards.py seating.py least_count.py spades.py
  history.py export_game.py import_game.py storage.py
tests/               # unit tests over the pure logic + AppTest smoke tests
.data/               # JSON persistence (gitignored), the localStorage analog
```

## Deliberate adaptations from the React spec

- `localStorage` → JSON files in `.data/` (a Streamlit server has no browser
  storage); writes are mirrored on every action and errors are swallowed.
- Routes → Streamlit multipage app; setup/play are phases of each game page.
- PWA/service worker/wake lock don't apply to a server-rendered app and are
  intentionally omitted.
- The walk-one-player-at-a-time entry overlays became a single dialog showing
  all active players in round play order (declarer first in declare mode) —
  same validation rules, fewer round trips.
