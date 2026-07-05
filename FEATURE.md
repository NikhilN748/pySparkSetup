# FEATURE.md — Card Game Scoreboards: Complete Feature Specification

> **Purpose of this file:** Hand this to an AI coding agent (Claude Code / Codex) working on an
> open-source project of the same kind, so it can implement every feature of this app there.
> Everything below describes the **actual implemented behavior** of this project (source-verified),
> not just the original design doc. Where behavior evolved past the original spec, the implemented
> behavior is what's written here.

---

## 1. Product overview

A **TV-first web app of card-game scoreboards** for live, in-person play. One device (usually a
phone acting as a remote) drives the score; the screen is cast to a TV that everyone in the room
reads from. The app is **local-first**: no accounts, no backend, works fully offline, and survives
a refresh mid-game. Multi-device sync is intentionally out of scope.

Two games are implemented end-to-end:

1. **Least Count** (2–8 players) — lowest total wins; players are eliminated over a cap.
2. **Spades** (2–10 players, default 5) — 13-round bid/trick game; highest total wins.

Plus shared infrastructure: a game registry, a table history/stats page, per-game settings
(themes, colors, house rules), CSV/JSON export, JSON backup import, PWA offline support, and a
screen wake lock.

---

## 2. Tech stack

| Concern | Choice |
|---|---|
| Build/dev | Vite (SPA, no SSR) |
| UI | React 18 + TypeScript |
| Routing | react-router-dom (`BrowserRouter`) |
| Styling | Tailwind CSS + a small set of design tokens |
| State | React Context + `useReducer`, one reducer per game |
| Persistence | `localStorage` (custom hooks, see §4) |
| Offline | Hand-written service worker + web app manifest (PWA) |
| Tests | Unit tests on all pure logic (scoring, seating, history, import) |

Explicitly **not** used: Redux, Firebase/Supabase, any backend, any browser storage other than
`localStorage`.

### Routes

```
/                    → HomePage (game picker from registry)
/history             → HistoryPage (archive + stats)
/least-count/setup   → LeastCountSetup
/least-count/play    → LeastCountPlay
/spades/setup        → SpadesSetup
/spades/play         → SpadesPlay
*                    → redirect to /
```

Provider nesting in `App.tsx`: `SettingsProvider > LeastCountProvider > SpadesProvider > Router`.
Both game states are always mounted, so switching games never loses either game's progress.

---

## 3. Architecture — the modular game shell

### 3.1 Game registry (`games/registry.ts`)

Single source of truth for available games. Home and routing read from it; adding a game means
adding one registry entry plus one folder of screens — no shell edits.

```ts
interface GameMeta {
  id: string            // 'least-count' | 'spades'
  displayName: string
  suit: string          // '♣' / '♠' — the game's icon
  tagline: string       // e.g. "Lowest score holds the table"
  minPlayers: number
  maxPlayers: number
  setupPath: string     // route to the setup screen
  available: boolean
}
```

### 3.2 Game context factory (`state/createGameContext.tsx`)

Every game context is built by one factory: give it `{ displayName, storageKey, reducer, empty }`
and it returns a `Provider` (reducer + localStorage mirror) and a typed `useGame()` hook that
throws outside its provider. Loading spreads the stored JSON over `empty` so older persisted
shapes gain defaults for newly added fields. Writes are wrapped in try/catch — if storage is full
or unavailable, play continues in memory.

### 3.3 Persistence

- `usePersistentState<T>(key, initial)` — generic hook mirroring a piece of state into
  localStorage. Details that matter: skips the very first write after hydration (don't re-save
  the loaded value); if the `key` prop changes it re-loads from the new key instead of writing
  the old value under it; all storage errors are swallowed.
- Storage keys in use: game state per game (via the context factory), `cgs.settings.v2`
  (settings), `cgs.history.v1` (finished-game archive).

### 3.4 Pure logic separation

All scoring/derivation lives in pure modules (`lib/leastCountScoring.ts`, `lib/spadesScoring.ts`,
`lib/seating.ts`, `lib/cards.ts`, `lib/history.ts`, `lib/importGame.ts`, `lib/exportGame.ts`)
with unit tests. **Derived values (totals, leader, danger, elimination, winner) are never stored —
they are recomputed from the rounds every render**, so they can never drift out of sync after an
edit/undo/import.

---

## 4. Shared domain: cards & seating

`lib/cards.ts`:

- `RANKS = A,K,Q,J,10,9,8,7,6,5,4,3,2` (Ace high), `SUITS = ♠,♥,♦,♣` (tie-break order ♠>♥>♦>♣).
- `rankValue`, `suitValue`, `isRedSuit`, `compareCardsDesc` (highest first, suit tie-break),
  `cardLabel`, `uid()` (crypto.randomUUID with Math.random fallback).
- **`seatByEntryOrder(names)`** — the implemented seating model: players sit **in the order their
  names were entered**. Player 1 (first name entered) is seat 1 and deals first. `drawnCard` is
  filled with a placeholder and is never shown; the UI displays **seat numbers**, not rank/suit.
  (An earlier design used a physical card draw to decide seating; the shipped app replaced it
  with entry-order seating. The `Player` shape kept `drawnCard` for compatibility.)

`lib/seating.ts` (shared by both games):

- `bySeat(players)` — stable sort by `seatOrder`.
- `seatRotation(players, roundNumber)` — turn order for a round: seat 1 deals, so round 1 starts
  at seat 2, round 2 at seat 3, wrapping (`start = roundNumber % n`). Round numbers are 1-based.

Shared `Player` shape (both games): `{ id: string, name: string, drawnCard: Card, seatOrder: number }`.

---

## 5. Setup flow (identical shape for both games)

Two steps, each full-screen and TV-legible:

1. **Player count** — a large stepper (`PlayerCountPicker`) bounded by the registry's
   min/max. Defaults: Least Count 4, Spades 5.
2. **Names** — one player at a time (`PlayerNameEntry`): one big input, progress dots, Enter or
   button to advance, Back walks to the previous name (or back to the count step). Copy tells the
   user to enter players **in seating order — whoever deals first goes first** (player 1 shows a
   "deals first" badge). Names: max 16 chars, must be non-empty; empty falls back to
   `Player N`. Optional `uniqueNames` mode rejects case-insensitive duplicates with the message
   "That name is already taken." and disables the advance button.

On start, the setup dispatches `INIT` with `seatByEntryOrder(names)` **plus the current house
rules from settings** (Least Count: eliminationCap + dangerBand; Spades: bagLimit + bagPenalty),
then navigates to the play screen. **A running game keeps the rules it began with** — changing
settings mid-game only affects the next game.

Both play screens redirect to their setup when `players.length === 0` (fresh load / after reset).

---

## 6. Least Count — full spec

### 6.1 State

```ts
interface LCRound {
  roundNumber: number
  scores: Record<playerId, number | null>   // null = already out, didn't play (renders "·")
  declarerId?: string                        // who declared that round (presentational only)
}
interface LeastCountState {
  players: Player[]
  rounds: LCRound[]
  status: 'playing' | 'ended'
  winnerId: string | null
  eliminationCap: number    // default 200 — out ABOVE this (200 ok, 201+ out)
  dangerBand: number        // default 170 — total AT/ABOVE reads danger
}
```

Constants: `MAX_ROUND_SCORE = 25` (a single hand can cost at most 25 points; every score input
clamps to 0..25), `DECLARE_MAX = 7`, `DECLARE_PENALTY = 25`.

### 6.2 Reducer actions

`INIT`, `ADD_ROUND {scores, declarerId?}`, `EDIT_CELL {roundNumber, playerId, value}`,
`UNDO_LAST_ROUND`, `END_GAME`, `LOAD {state}` (validated backup), `RESET`.

Rules enforced **in the reducer** (not just the UI):

- All scores clamped to `0..MAX_ROUND_SCORE` and rounded (`Math.round(n) || 0`).
- `ADD_ROUND` ignores input when ended; eliminated players get `null` for the round.
- `EDIT_CELL` cannot edit a `null` cell (player was already out that round); editing clears
  `ended`/`winnerId` and re-settles.
- `UNDO_LAST_ROUND` removes the last round and can **revive** an ended game (re-settle).
- After every mutation a `settle()` pass applies the auto-end rule (below).
- `LOAD`: an explicitly `ended` backup stays ended; a `playing` backup is re-settled.

### 6.3 Derived standings (pure, per render)

For each player: `total` (sum of non-null cells), `roundsPlayed`, `isEliminated`
(`total > eliminationCap`), `isLeader` (lowest **active** total), `isTrailing` (highest active
total, never also leader), `isDanger` (`!eliminated && total >= dangerBand`).

Nuances:

- **No leader/trailing color until scores diverge** — while every active total is equal (e.g.
  everyone at 0 at the start) nobody reads green or red.
- Ties for lowest → **all** tied players are leaders. Ties for highest → all read trailing.

### 6.4 Winner & end of game

- `computeWinnerIds`: all active players holding the lowest total (**ties share the win**).
- Auto-end: the game ends on its own when **only 2 active players remain — but only if it started
  with more than 2** (a two-handed game must be ended manually).
- Manual **End game** button ends anytime; winner computed the same way.

### 6.5 Round entry — two modes (user-selectable in settings)

The play screen's **"+ Round"** opens a centered overlay; which one depends on the
`entryMode` setting (`'declare'` — the default — or `'manual'`). The board behind never scrolls.
Only **active** players, in **round play order** (seat rotation for the upcoming round with
eliminated players filtered out), are walked through.

**A. Declare mode (`DeclareEntryOverlay`) — 3 phases:**

1. **Declarer** — "Who declared least count?" Grid of active players (seat number + name).
   Sub-copy: "Their hand must be worth {declareMax} or less."
2. **Counts** — walk each player's raw hand count, **declarer first**, then the rest in play
   order. The declarer's input is capped at `declareMax` (house rule, default 7); everyone else
   at `MAX_ROUND_SCORE` (25). Numeric input, 2 digits max, clamped live, Enter advances,
   autofocus + select on each step, Back steps backward (from the first player back to the
   declarer picker).
3. **Confirm** — shows the auto-computed outcome in plain language before saving:
   `"{name} declared {n} — CORRECT/WRONG"`, an explanation line, who scores 0, and the final
   per-player score list. Back returns to the last count; **Save round** submits.

   **Declare scoring rule** (`computeDeclareRound(counts, declarerId, penalty)`):
   - Declarer is **correct** only if their count is **strictly lower** than every other player's.
     Then: declarer scores **0**, everyone else takes their own count.
   - Otherwise (someone tied or beat them): declarer takes a flat **+penalty** (house rule,
     default 25); whoever holds the true lowest count among the others (**all ties included**)
     scores **0**; the rest take their own count.
   - The saved round stores the **final** scores plus `declarerId` (shown as a brass dot in the
     ledger with a "Declared least count" tooltip, and as a "Declared by" column in CSV).

**B. Manual mode (`ScoreEntryOverlay`):**

- One player at a time: seat + name shown automatically, user types only the score
  (numeric, ≤2 digits, clamped 0..25), Enter/Next advances, Back steps back (or cancels from
  the first player). Header shows `Round N` and progress `i / n`. The first player shows a
  "Starts this round" badge.
- **Validation:** every Least Count hand has a winner who goes out with 0 — if **no player
  scored 0**, the save is blocked with the error "One player must score 0 (the round's winner).
  Set the lowest to 0." and the flow jumps back to the first player.

### 6.6 Play screen layout

- **Header:** back to Games, game title, then (on wider screens) a leader chip
  `🏆 {name} · {total}`, Settings button, Export menu, **Undo** (disabled with no rounds or when
  ended), **End game** (danger style, hidden when ended), **+ Round** (disabled when ended).
- **Player cards row:** one card per player in seat order (see §9 for the card spec). Wraps
  2-across on phones, 3 on small tablets, and locks to an exact N-across single row on large
  screens (CSS grid with `--cols` variable; a 64px spacer column aligns the row with the
  ledger's round-number column).
- **Score-pad ledger (`ScorePadLedger`):** columns = players (fixed seat order — columns never
  re-sort), rows = rounds top→down, first column = the real round number. **Sticky header** (names)
  and **sticky TOTAL footer** pinned while rounds scroll. Cells: the player's score that round;
  `·` for null (was out); a brass `•` prefix marks the round's declarer. Empty state row when no
  rounds. TOTAL cells colored by status via CSS variables (leader `--c-low`, trailing `--c-high`,
  eliminated `--c-out` + 50% opacity; neutral otherwise). All numerals tabular (`tabular-nums`).
- **Cell editing:** every played (non-null) cell is a tappable button ("Tap to fix this score") →
  inline numeric input; Enter or blur commits (clamped 0..25), Esc cancels. Dispatches `EDIT_CELL`.
- **Footer:** when playing — `Round {N} starts with {name}` (from `roundPlayOrder`), plus
  `Out at {cap+1}+ · last player in wins · {k} still in`.

### 6.7 Winner scene

Full-screen overlay when `status === 'ended'`: "Hand over" kicker; a rising, floating emerald
winner card with a sheen sweep, 🏆, the winner name(s) and total; a shimmering gradient headline —
`"{name} holds the table"` or, for shared wins, `"{names} share the table"` (names joined
with " & "). Buttons: **Review board** (dismisses the overlay so the final board can be
inspected — the overlay does not return until reload) and **New game** (archives to history,
resets state, navigates to setup).

---

## 7. Spades — full spec

The app **records bids and tricks won and computes score — it does not simulate trick-taking.**

### 7.1 State

```ts
interface RoundEntry { bid: number; tricks: number }
interface SpadesRound { roundNumber: number; entries: Record<playerId, RoundEntry> }
interface SpadesState {
  players: Player[]
  rounds: SpadesRound[]                       // committed rounds only
  draft: Record<playerId, RoundEntry>         // the round currently being entered
  editingRound: number | null                 // when set, Save writes back to this round
  stashedDraft?: Record<playerId, RoundEntry> | null  // current-round draft parked during an edit
  status: 'playing' | 'ended'
  winnerId: string | null
  bagLimit?: number                           // house rule, default 5
  bagPenalty?: number                         // house rule, default 50
}
```

Constants: `TOTAL_ROUNDS = 13`, `BAG_LIMIT = 5`, `BAG_PENALTY = 50`.

### 7.2 Round structure

- 13 rounds; round `N` deals `N` cards per player, so bid and tricks are each in `0..N`.
- `currentRoundNumber(state) = editingRound ?? rounds.length + 1`.
- Turn rotation via shared `seatRotation` — the footer shows `"{starter} bids first"`.
- **Single-screen entry:** the current round's **Bid** and **Won** live as small − / + steppers
  **inline on each player card** (no phases, no modal). Fill bids as the table bids, play the
  hand, fill tricks won, hit **Save round**.

### 7.3 Reducer actions & live clamps

`INIT`, `SET_BID`, `SET_TRICKS`, `SAVE_ROUND`, `UNDO_LAST_ROUND`, `EDIT_ROUND {roundNumber}`,
`CANCEL_EDIT`, `END_GAME`, `LOAD`, `RESET`.

- `SET_BID` clamps to `0..N` for the current round.
- `SET_TRICKS` clamps to a **dynamic ceiling**: `N − (tricks already claimed by everyone else)` —
  the total can never exceed the cards dealt, enforced at input time. (The card's Won stepper max
  is `ownTricks + remainingUnclaimed`.)
- `SAVE_ROUND` is a no-op unless **tricks balance**: `sum(tricks) === N`. On save: commit
  (append, or replace the round being edited), reset the draft to zeros (or **restore the stashed
  draft** if this save was an edit of an old round), clear `editingRound`/`stashedDraft`, then
  settle: if `rounds.length >= 13`, status → `ended` with winner computed; otherwise stay/return
  to `playing`.
- `EDIT_ROUND`: loads a saved round into the draft, sets `editingRound`, and **stashes the
  in-progress current-round draft** so nothing typed so far is lost (if already editing another
  round, the original stash is kept — hopping between rounds mid-edit doesn't overwrite it).
  Also clears `ended` while editing.
- `CANCEL_EDIT`: restores the stashed draft and re-settles (so an ended game returns to ended).
- `UNDO_LAST_ROUND`: pops the last round and **loads its entries into the draft** so they can be
  fixed and re-saved; clears any edit state; game returns to `playing`.
- `LOAD`: validated backup; `playing` backups are re-settled so 13 imported rounds end the game
  instead of stranding it on a phantom round 14.

### 7.4 Scoring (pure — `lib/spadesScoring.ts`)

For a player in round `N` with bid `b`, tricks `t`:

```
if N == 13 and b == 0:  score = +100 if t == 0 else -100   # round-13 nil
else:                    score = b*10 if t >= b else -b*10
```

- Overtricks never add to the round score — they become **bags**: `bags = max(t − b, 0)`.
- Nil (`b == 0`) in rounds 1–12 scores 0.
- **Bag penalty:** every `bagLimit` accumulated bags costs `bagPenalty` points. Totals:
  `total = Σ roundScore − floor(totalBags / bagLimit) × bagPenalty`.
- **Totals are always rebuilt by replaying every saved round in order** (never incrementally),
  so bag-penalty timing stays correct after any edit/undo/import.
- `playerCells(state, playerId)` produces the per-round display cells, attributing each bag
  penalty to **the round where the player's running bag count crosses the next multiple of
  bagLimit** (tracks charged lines so no threshold is charged twice).
- `madeContract(N, b, t)` — round-13 nil: `t === 0`; otherwise `t >= b`. Drives the ✓/✗ chip.
- Leader = **highest** total (high is good — the opposite of Least Count); no leader color until
  totals diverge; ties on top share the win (`computeWinnerIds`).

### 7.5 Validations & guidance (footer)

- **Blocking:** Save round disabled until tricks balance; the footer shows
  `Tricks won {sum} / {N}` with `✓` when balanced or `— needs {N} to save (every trick is taken)`
  in amber when not.
- **Non-blocking:** bids are free (each capped at N). The footer shows the bid total plus a hint:
  under N → `· under {N} — bags ahead` (amber); over N → `· over {N} — someone gets set`.

### 7.6 Play screen layout

- **Header:** back link, title, a round chip `Round {n} / 13 · {n} cards` (or `Final`), and —
  when editing — an amber chip `Editing round {n}` with an ✕ to cancel the edit. Right side:
  Settings, Export menu, Undo (disabled with no rounds), End game (hidden when ended),
  **Save round** / **Update round** (label switches while editing; disabled until balanced;
  hidden when ended).
- **Player cards row:** same responsive grid as Least Count (no spacer column). Each Spades card
  (see §9) shows seat, name, animated total, a `Bags {x} · Pen −{y}` stat line (penalty in the
  "set" color when nonzero), a result chip `✓ made · b/w` or `✗ set · b/w` (shown once the player
  has any bid/won entered, always in round 13), and the inline Bid/Won steppers on an ivory strip
  (steppers hidden after the game ends).
- **Round grid (`SpadesRoundGrid`)** — transposed from Least Count: **one row per player** (seat
  order, sticky first column with the player name, leader name in the leader accent), **one
  column per saved round** (`R1…Rn`). Each cell: the round score formatted with an explicit sign
  (`+30`, `-20`, `0`); positive ivory, negative in the "set" color, zero dimmed; beneath it, when
  nonzero, a small amber line `Bags {x} −{penalty}`. Column headers are buttons —
  **tap a round header to edit that round** (hint text: "tap a round to edit"); the header of the
  round being edited is highlighted. Empty state message before any round is saved.
- **Footer:** the bid/trick validation summary described above plus `{starter} bids first`.
- **Winner scene (`SpadesWinner`):** same pattern as Least Count's; the winner card uses the
  configured leader accent; co-winners share the headline.

---

## 8. Settings (per-game, persisted, live)

A Settings button on each play screen opens a modal panel (`SettingsPanel`) scoped to that game.
Two fully independent slices (`settings.leastCount`, `settings.spades`) under one storage key
(`cgs.settings.v2`) — changing one game never touches the other. Older persisted settings are
**deep-merged over defaults** on load so new fields always exist.

### 8.1 Card templates (themes) — per game

Three looks, each rendering the same data: **Parlor** (rich gradient cards that float, glow,
shine), **Minimal** (flat ivory editorial cards — color lives on the number and a top edge bar),
**Tactical** (dark mono terminal cards, scanlines, hard edges, inverted status bar). Selection UI
is a list with name + blurb; applies instantly.

### 8.2 Status colors — per game, per state

Color pickers with 5 curated swatches per state **plus a native custom color picker** ("+").
The chosen colors are written to CSS variables on `document.documentElement` (both games' sets
always present, no cross-talk):

- Least Count → `--c-low` (lowest total / leader, default `#27C26A`), `--c-high` (highest
  total, default `#D23B3B`), `--c-out` (eliminated, default `#0C0A08`).
- Spades → `--s-leader` (top of board, default brass `#C9A24B`), `--s-made` (hit the bid,
  default `#27C26A`), `--s-set` (missed the bid / negative, default `#D23B3B`).

### 8.3 House rules — per game, preset buttons

Header note: "Applies when you start a new game — a running game keeps its rules."

- Least Count: **Elimination cap** (100/150/200/250), **Danger from** (80/130/170/220),
  **Declare max** (5/7/10), **Wrong declare** penalty (10/15/20/25).
- Spades: **Bag limit** (3/5/7/10), **Bag penalty** (30/50/100).

### 8.4 Round-entry mode (Least Count only)

`Declare least count` (default; "Pick who declared (0–7), reveal the rest — scores
auto-computed") vs `Manual entry` ("Type each player's final score yourself").

### 8.5 Live preview & reset

The panel's right half renders real player-card components with sample data (Least Count:
leader/trailing/out; Spades: leader/made/set) that restyle instantly as the user changes theme or
colors. A "Reset {game} to defaults" link restores that game's slice only.

---

## 9. The player-card visual system

**Player = a standing playing card** — the signature element. Card aspect ratio 3:4.2, max width
~190px, dealt in on load with a staggered delay (`dealIndex * 70ms`).

Least Count card statuses: `leader` ("Leading" + ▾ glyph — lowest points down), `trailing`
("Highest Number" + ▴), `safe` ("In play"), `out` ("Out"). Status accents come from the CSS
variables above. Per template:

- **Parlor:** neutral cards are ivory gradient with an inner ring; leader/trailing cards flood
  with a gradient built from the accent (`color-mix` light→accent→dark), glow-pulse, and a sheen
  sweep; the leader also gently floats; trailing shakes subtly. **Out** flips to a dark
  face-down card with a rotated bordered "OUT" stamp, dimmed name, and small total.
- **Minimal:** always ivory; leader/trailing/out get a 5px top edge bar and a colored numeral;
  out also drops to 60% opacity.
- **Tactical:** dark card, scanline overlay, full-width inverted status bar at top (accent
  background, dark text), `S{seat}` tag, mono name/numeral; trailing trembles.

Card face contents (Least Count): seat corner marks (top-left + rotated bottom-right, "N / seat"),
name (truncating), the big **animated total**, and a status pill. Spades cards (§7.6) follow the
same three templates with leader-only accenting.

**AnimatedNumber:** totals roll to their new value over ~280ms with cubic ease-out
(requestAnimationFrame); renders instantly under `prefers-reduced-motion`.

---

## 10. Export / import (per game, in the play header)

`ExportMenu` dropdown with three items (CSV/JSON disabled until at least one round exists):

1. **Download CSV** — "Score grid for spreadsheets". RFC-4180 quoting (quote only when a cell
   contains comma/quote/newline; double embedded quotes), CRLF line endings. Filename
   `{game}-{YYYYMMDD-HHMM}.csv` (local time stamp so files sort and don't collide).
   - Least Count CSV: the grid (`Round, <player names…>, Declared by`; null cells as `·`;
     TOTAL row), a blank line, then a standings summary (`Player, Total, Rounds played, Status`
     where Status ∈ Out/Leader/Danger/In).
   - Spades CSV: standings summary (`Player, Raw score, Bags, Penalty, Total`), blank line, then
     long-format per-round detail (`Round, Player, Bid, Tricks, Score, Bags, Penalty`).
2. **Backup JSON** — "Full game — keep or re-import later". The entire game state, pretty-printed,
   as `{game}-backup-{stamp}.json`.
3. **Import backup…** — file picker (`.json`). If a game is in progress, a confirm dialog first:
   "Importing a backup replaces the current game. Continue?". Invalid JSON → "That file isn't
   valid JSON." Validation errors render inline in the menu.

Downloads use a Blob + temporary object URL + programmatic anchor click, then revoke.

### Import validation (`lib/importGame.ts`) — defensive by design

A backup is user-supplied: possibly the wrong game's file, hand-edited, or an older shape.
Parsing returns `{ state } | { error }`; anything that would break scoring (NaN, strings,
out-of-range) is **rejected, never silently persisted**:

- Structural checks: players array of valid players (non-empty string id, string name, numeric
  seatOrder, valid card), **unique ids**, rounds array, `status ∈ {playing, ended}`.
- Wrong-game detection: a round without the expected shape yields "This looks like a different
  game's backup — it isn't a {game} file." Generic failures: "This file isn't a valid game
  backup." Broken numerics: "This backup has invalid score data and can't be loaded."
- Values are clamped into legal ranges (LC scores 0..25; Spades bid/tricks 0..roundNumber;
  round numbers 1..13 for Spades).
- A `winnerId` not matching any player is dropped; an `editingRound` not matching a saved round
  is dropped; missing house rules fall back to defaults; a Spades draft is rebuilt so **every**
  player has an entry.
- On success the state is dispatched via `LOAD` (which re-settles, see reducers).

---

## 11. Table history & stats (`/history`)

Finished games are archived to localStorage (`cgs.history.v1`, capped at the most recent 200)
**when the user taps "New game" from the winner screen** (only if the game ended with ≥1 round).
Entry shape: `{ id, gameId, endedAt: ISO, roundsPlayed, players: [{name, total}], winnerNames[] }`
(ties share the win). Loading filters malformed entries; storage errors never block play.

The History page (linked from the Home footer, "📜 Table history & stats"):

- **Filter chips:** All games / ♣ Least Count / ♠ Spades — filter both panels.
- **Hall of fame** (leaderboard table): per player — Games, Wins, Win %, Avg total, and current
  win **Streak** (🔥 n when >1). Players matched **case-insensitively** across games (display
  name = first seen). Sorted by wins, then win rate, then games. 🏆 marks the top row (if they
  have >0 wins). Streak = consecutive wins counting back from that player's most recent game.
- **Recent games** list (newest first): game name, `MMM d · h:mm` date, rounds played, and every
  player with their total — winners highlighted with 🏆.
- **Empty state** explains how history gets populated, with a "Pick a game" CTA.
- **Clear history** with a two-step inline confirm ("Really erase all history?" / "Keep it").

---

## 12. Home page

Kicker "The table is set", big title, subtitle "Pick a game. The TV keeps score." Game cards
render **by mapping over the registry** with the deal-in stagger; each card shows the game's
suit glyph, name, tagline, and player range, and links to its setup route. Footer links to
history.

---

## 13. PWA / offline / TV concerns

- **Web app manifest:** name "Card Game Scoreboards", short name "Scoreboards", standalone
  display, any orientation, background/theme `#1B1410`, SVG icons (any + maskable).
- **Service worker** (hand-written, cache name `cgs-v1`): `skipWaiting` on install; on activate,
  delete old caches and claim clients. GET-only, same-origin only (fonts etc. left to the
  browser). **Navigations: network-first**, caching the fresh shell at `/index.html` and falling
  back to the cached shell offline. **Static (hashed) assets: cache-first**, caching successful
  responses on first use. Result: once visited, the app loads with no network at all.
- **Screen wake lock** (`useWakeLock` hook, active on both play screens): requests
  `navigator.wakeLock('screen')`; silently no-ops where unsupported/denied (low battery etc.);
  because the browser releases the lock when the tab is hidden, it **re-requests on every
  visibilitychange back to visible**; releases on unmount.
- SPA-fallback configs for hosting (`_redirects`, `vercel.json`).

---

## 14. Design system — "The Parlor Score Pad"

Visual thesis: four friends around a table, the TV is the communal score pad, each player is a
standing playing card. Deliberately not the generic AI-default looks.

### Color tokens (exact values)

```
--felt-espresso  #1B1410   /* app background — warm paneled-room dark, NOT casino green */
--felt-panel     #241B15   /* raised panels, ledger surface */
--card-ivory     #F2EAD6   /* card faces, score-pad paper */
--ink            #0C0A08   /* card-back ink / eliminated black */
--brass          #C9A24B   /* neutral chrome, borders, focus ring */
--lead-emerald   #27C26A   /* leader (Least Count default) */
--warn-amber     #E8A13A   /* approaching elimination / warnings */
--crit-red       #D23B3B   /* critical / errors / set */
```

Suit red uses crit-red; suit black uses ink. Multi-accent on purpose — no single "the accent".
Status colors are user-configurable (§8.2); the tokens are the defaults.

### Typography (two faces, no third)

- **Display:** Bricolage Grotesque — headers, player names, big totals.
- **Data/ledger:** Space Mono — every score numeral, labels, small-caps tracking-wide kickers.
- All key sizes viewport-relative via `clamp()` so the board reads from 8+ feet; totals are the
  largest type on screen. All numerals use `font-variant-numeric: tabular-nums`.

### Ambient details

- Body background: warm radial gradient + a faint (4% opacity) crosshatch "felt weave" overlay
  via fixed `::before`.
- `.card-back` utility: classic red lattice (repeating 45° stripes on `#7a1020`) for face-down /
  eliminated cards.
- Structure is information: seat numbers are the only sequence markers on cards; the ledger's
  left column is the real round number. No decorative 01/02 numbering.

---

## 15. Motion (disciplined; one orchestrated moment per screen)

| Moment | Behavior |
|---|---|
| Deal-in (page load) | Cards slide/flip up in sequence, 70ms stagger |
| Score commit | Totals roll to the new value (~280ms cubic ease-out) |
| Leader | Emerald/accent glow pulse; Parlor leader also floats gently |
| Trailing/danger | Subtle shake/tremble; amber accents — never strobing |
| Elimination | Card flips face-down (flip-out animation) with an OUT stamp |
| Winner | Card rises + floats, sheen sweep, shimmering gradient headline |
| Overlays | Scale/fade in (`overlayIn`) |

**`prefers-reduced-motion: reduce` is fully respected**: a global CSS rule collapses all
animations/transitions to ~0ms, and `AnimatedNumber` checks the media query and renders final
values instantly.

---

## 16. Accessibility & conventions (quality floor)

- Visible keyboard focus everywhere: global `:focus-visible` brass outline, never removed.
- Large tap targets (the phone is a remote); responsive down to mobile (cards wrap 2/3-across;
  tables scroll within their panels; sticky headers/footers/columns keep orientation).
- `aria-label`s on icon-only and swatch buttons; `aria-hidden` on decorative layers; tooltips
  (`title`) on tap-to-edit affordances.
- Numeric inputs use `inputMode="numeric"` with regex-guarded input (`^\d{0,2}$`) and live
  clamping; Enter advances; Esc cancels inline edits; autofocus + select-all per step.
- Copy is plain and active: buttons say what happens ("Save round", "End game"), errors state
  what went wrong and how to fix it.
- All colors/type derive from tokens — no ad-hoc hex in components (status colors go through the
  CSS variables).

---

## 17. Suggested file map (for porting)

```
src/
├── games/registry.ts                 # game registry (§3.1)
├── App.tsx                           # providers + routes
├── pages/
│   ├── HomePage.tsx                  # registry-driven picker
│   ├── HistoryPage.tsx               # archive + stats (§11)
│   ├── leastcount/{LeastCountSetup,LeastCountPlay}.tsx
│   └── spades/{SpadesSetup,SpadesPlay}.tsx
├── components/
│   ├── common/  # AnimatedNumber, Button, ExportMenu, GameCard, PlayerCountPicker,
│   │            # PlayerNameEntry, PlayingCard, SettingsButton, SettingsPanel, TVStage
│   ├── leastcount/  # DeclareEntryOverlay, ScoreEntryOverlay, ScorePadLedger, WinnerScene
│   └── spades/      # SpadesPlayerCard, SpadesRoundGrid, SpadesWinner
├── state/   # createGameContext, LeastCountContext, SpadesContext, SettingsContext,
│            # leastCountReducer(+test), spadesReducer(+test), usePersistentState
├── lib/     # cards, seating(+test), leastCountScoring(+test), spadesScoring(+test),
│            # history(+test), exportGame, importGame(+test), useWakeLock
└── types/{leastcount.ts, spades.ts}
public/  # manifest.webmanifest, sw.js, icons, _redirects
```

`TVStage` is the shared full-height page frame (max-width stage, consistent padding) every
screen renders inside. `Button` has `primary` (brass), `ghost`, and `danger` variants.

---

## 18. Test coverage expectations

Unit tests exist for every pure module and both reducers. When porting, cover at minimum:

- Least Count scoring: totals, leader/trailing/danger/elimination boundaries (200 in, 201 out;
  danger at exactly 170), no-color-until-spread, tie handling, auto-end (>2 players only),
  declare rule (correct/strict-lower, tie → wrong, penalty, lowest-of-others zeroed incl. ties).
- Spades scoring: round score table incl. round-13 nil ±100 and nil-0 in rounds 1–12, bags,
  bag-penalty thresholds charged once and attributed to the crossing round, totals-by-replay
  after edits, winner ties.
- Seating rotation (round N starts at seat (N mod n)+1 pattern, wrapping).
- Reducers: clamping, tricks-balance gate, edit/stash/cancel flows, undo revives an ended game,
  LOAD re-settling.
- Import: wrong-game files, broken numerics, clamping, dropped winnerId/editingRound, draft
  rebuild.
- History: entry building, case-insensitive stat merging, streaks, cap at 200 entries.
