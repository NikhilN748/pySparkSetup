# pySparkSetup

A personal workspace for PySpark practice and side projects. The highlight of
this branch is **Card Game Scoreboards** — a TV-first Streamlit app for keeping
score at live card games.

## 🃏 Card Game Scoreboards (`scoreboards/`)

A multipage Streamlit app for scoring **Least Count** and **Spades** at a real
table: one phone drives the score, the screen is cast to a TV everyone reads
from. Built from the full product spec in [`FEATURE.md`](FEATURE.md).

**Features**

- ♣ **Least Count** (2–8 players) — lowest total wins, elimination cap, danger
  band, declare-mode scoring with auto-computed outcomes, or manual entry
- ♠ **Spades** (2–10 players) — 13-round bid/trick scoring with bags, bag
  penalties, round-13 nil (±100), and full round editing
- 📜 **Table history** — hall of fame with win rates and streaks, recent games
- ⚙️ Per-game settings: house-rule presets, three card-face themes, custom
  status colors
- ⬇️ CSV export (RFC-4180), JSON backup, and defensively validated import
- 💾 Local-first: state persists to JSON files, so a refresh never loses a game

**Run it**

```bash
cd scoreboards
pip install -r requirements.txt
streamlit run Home.py
```

**Test it** — all scoring logic lives in pure, unit-tested modules
(including Streamlit AppTest smoke tests):

```bash
cd scoreboards
pip install -r requirements-dev.txt
python -m pytest tests
```

See [`scoreboards/README.md`](scoreboards/README.md) for architecture notes.

## 📂 Everything else

| Folder | Contents |
|---|---|
| `Pyspark_ETL/` | PySpark practice scripts: an Extract/Transform/Load pipeline, window functions, data-skew handling, JDBC reads, interview prep, and earlier single-file Spades scorers |
| `Jupyter_Notebooks/` | Practice notebooks (Play Store analysis, LinkedIn questions, FMCG exercises) |
| `Data_Files/` | Sample datasets used by the scripts and notebooks |
| `bestseller/` | PySpark bestseller-recommendation pipeline (reference code; depends on external `common.*` modules not in this repo) |
| `FEATURE.md` | The complete feature specification the scoreboards app was built from |

## Requirements

- Python 3.13+ (developed on 3.14)
- Streamlit + pandas for the scoreboards app (`scoreboards/requirements.txt`)
- PySpark for the ETL scripts and notebooks

## Workspace checks

From the repository root:

```bash
uv sync --dev
uv run ruff check .
uv run pytest
```

The `bestseller/` directory is design-pattern reference material. It depends on
packages from its original project and is not part of this workspace's runnable
or tested surface.
