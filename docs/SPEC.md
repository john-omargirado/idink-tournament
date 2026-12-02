# IDink Tournament Manager: SPEC

Status: design agreed, ready to build. Companion files: SCHEMA.md, API.md, MILESTONES.md.

## 1. Purpose

A local, installable pickleball tournament manager for IDink (three courts, Irosin, Sorsogon). It is modeled on the Club 4706 tournament system but is a fresh codebase and is standalone (not connected to any booking system). Staff run doubles tournaments, enter scores, and show live brackets on a TV and on phones.

Differences from Club 4706:
- Doubles only, with pre-made pairs. No 4-player team draw and no team randomizer.
- No seeding for pool placement. Placement is random only.
- Installer with local data that survives updates (see section 4).

## 2. Platform and packaging

- Windows only.
- Backend: FastAPI, bundled with PyInstaller. It serves the built Vue app and opens the default browser on launch.
- The server starts only when the user launches the app (not with Windows). It uses a fixed default port and falls back automatically to another free port if taken.
- Installer: Inno Setup, unsigned in v1. Provide staff instructions for the Windows SmartScreen prompt.
- Releases are built from a private GitHub repo. The developer hands each installer to IDink by shared link or USB. No in-app update check in v1.
- Versioning: semantic versioning. An About screen shows the version and a bundled changelog.

## 3. Stack

- Backend: FastAPI, SQLAlchemy 2.0, Pydantic, Alembic, sync routes, SQLite in WAL mode.
- Tournament logic lives in a pure Python module (`engine/`) with no imports from FastAPI, SQLAlchemy, or the database. Routers are thin: load data, call the engine, save results.
- Frontend: Vue 3, Vite, TypeScript, Pinia, Vue Router, Tailwind.
- UI is English only, but all user-visible text goes through a translation layer so Filipino can be added later.

## 4. Data location, updates, and backups

- The SQLite file lives in `%APPDATA%\IDinkTournament\` (the exact folder name can be chosen at build time). It is never stored in the install folder, so reinstalling or updating never touches it.
- Every schema change is an Alembic migration. Rules:
  - Migrations only add or transform. They never drop user data without first copying it.
  - SQLite requires Alembic batch mode for column changes.
  - The database stores its schema version (see `app_meta` in SCHEMA.md).
- On every launch the app: checks the schema version, makes a timestamped backup, then runs pending migrations.
- If a migration fails: automatically restore the pre-update backup, show a plain error message, and keep the app on the old data.
- If an older app version opens a database from a newer version: refuse to start with a clear message telling the user to install the latest version.
- Testing: keep a real database file from every released version as a fixture in the repo. An automated test upgrades each fixture to the latest schema and checks the data is intact. This test must pass before every build.
- Backups (stored in a `backups` folder beside the data):
  - At app start.
  - Before each migration.
  - Every 30 minutes while a tournament is in progress.
  - Keep the last 20 automatic snapshots.
  - Manual buttons: backup now, export, and restore.
- Crash safety: every action commits to the database immediately. There is no "save" button and no state held only in memory. After a bad shutdown the app reopens straight into the active tournament with nothing lost.

## 5. Access and security

- One main PC runs everything and is used for score entry and settings.
- Organizer PIN:
  - Stored hashed, never in plain text.
  - A session token lasts until the browser closes or 12 hours, whichever comes first.
  - At first setup a one-time recovery code is shown and can reset the PIN.
- The server listens on the local network so other devices can open the read-only live page. A setting turns LAN access off entirely.
- Read-only is enforced on the server with an auth dependency on every write and settings endpoint. Hiding buttons in Vue is not enough.
- Public (LAN) endpoints expose only data needed for the live page: bracket, standings, match status, next-up queue. They never expose phone numbers or notes.

## 6. People and registration

- Permanent player roster reused across tournaments.
  - Required: name, gender, skill level.
  - Optional: nickname, phone, birth year (not full birthdate), notes.
  - No email or address in v1.
  - "Delete player" anonymizes the name and clears optional fields but keeps match results intact.
- Doubles only. A pair is created as an entry in one division, made of two roster players.
- A player may enter several divisions in the same tournament. The scheduler blocks any match that conflicts with that player's current court or rest period, across all divisions.
- Match history is tied to individual players, so profiles still work when partners change.
- Entry methods:
  - Manual entry with roster search (repeat players are picked, not retyped).
  - CSV import with a downloadable template and a preview step that flags duplicates and errors before saving.
- Each entry has a paid or not paid flag. No waivers or waitlist in v1.
- If a partner drops out before the bracket is locked, the organizer can swap in a replacement player.
- Player profile page (v1): lifetime win-loss and tournament results. No ratings and no leaderboard in v1.

## 7. Tournament lifecycle

States: `draft`, `registration`, `locked` (pools generated), `in_progress`, `completed`, `archived`.

- Only one tournament is active at a time. Many can exist as draft, completed, or archived.
- Unlocking after pools are generated is allowed only before any match is scored, and requires confirmation (it discards the draw).
- Late entries after lock are allowed only into a division with no in-progress, scored, or forfeited match. Adding one requires confirmation, discards only that division's pools, pool entries, generated matches, and locked draw, and returns the division to setup for a full new draw. Other divisions are unchanged.
- "Duplicate as new tournament" copies settings and divisions only (scoring rules, court list, priorities). It does not copy entries or results.
- A sample data generator exists only in development builds, never in the installer.

## 8. Divisions

- Configurable per tournament: game type is doubles, plus gender grouping (men, women, mixed), skill level (novice, low intermediate, etc.), and optional age. The organizer creates divisions by combining these.
- Example divisions: Novice Men, Novice Women, Novice Mixed, Low Intermediate Men.
- Each division has a priority number used by the scheduler (section 11).

## 9. Formats

Format is suggested by entry count and can be overridden:

| Entries in division | Suggested format |
|---|---|
| fewer than 2 | cannot run (minimum 2 pairs) |
| 2 to 5 | one round robin, standings decide the winner |
| 6 or more | pool play into single elimination |

- Optional third-place match toggle per division. No consolation bracket in v1.
- No double elimination, swiss, or king of the court in v1.

### 9.1 Pool play

- Pool placement is random only, within the pair's own division. There is no seeding and no snake seeding.
- Pool sizes are balanced so they differ by at most 1 (7 pairs in pools of 4 become pools of 4 and 3).
- The draw is performed on a roulette draw screen (section 9.1.1). After the reveal, the organizer can still drag pairs between pools before locking.
- Top 2 per pool advance by default (configurable).

### 9.1.1 Draw screen (roulette)

Carried over from the Club 4706 system: a pair is announced, a roulette spins through the pools (Pool A, Pool B, Pool C, and so on), lands on one pool, and the pair is placed under that pool.

How it works:
- The organizer opens a division and presses Start Draw. The division must have at least 6 pairs (the pools format) and all entries must be final.
- Pool sizes are fixed first so they differ by at most 1, with the larger pools first (7 pairs in 2 pools: Pool A gets 4, Pool B gets 3).
- The server creates the whole draw up front and stores it hidden: it shuffles the order of the pairs with a stored random seed, then for each pair picks a pool at random among the pools that still have space, weighted by how many spaces each pool has left. The weighting makes every balanced split of the pairs equally likely, and the sizes can never end up unbalanced.
- Each reveal step announces the next pair (its name appears), then the roulette spins through the pool names, slows down, and lands on one pool. The pair then animates into that pool's card and the card updates.
- Pools that are already full are dimmed and the wheel never lands on them. When only one pool still has space, the spin is shortened (the result is forced), but it still plays so the draw feels the same.
- The spin is only a visual reveal. The result is decided by the server before the animation, so the browser can never change or influence it, and a refresh never changes the outcome.
- Unrevealed results are never sent to any browser (organizer or LAN viewer). The server reveals one step at a time, so neither the upcoming pair order nor the upcoming pool placements can be seen early. The screen only knows the pool names, the pool sizes, and which pairs are already placed.

Controls:
- Next (reveals one pair) and Auto (reveals pair after pair until finished, with a short pause between).
- Speed: normal, fast. Skip animation for the current step. Reveal all instantly.
- Pause during auto.
- A reduced-motion setting (and the OS "reduce motion" preference) replaces the spin with a quick highlight and fade.
- Optional sound toggle (off by default).

Behavior:
- Progress is saved on every reveal. If the PC loses power or the browser closes mid-draw, reopening the division resumes at the last revealed step with the same result.
- When all pairs are revealed, the organizer can: keep the draw and lock, redo the draw (new seed, confirmation required, discarded draw is logged), or drag pairs between pools first. Drag changes are validated (pool sizes still differ by at most 1) and logged.
- The draw is performed per division, and a Draw next division shortcut moves through the divisions in priority order.
- Every draw writes an audit log entry with the seed, and every redo and drag adjustment is logged too.
- A pair that shares a player with another division is unaffected, since draws are per division and random.
- Once the division is locked, the draw can no longer be redone (unlocking follows the normal rule: only before any match is scored).

### 9.2 Pool standings and tiebreakers

Order:
1. Wins (win-loss record)
2. Head-to-head
3. Point differential
4. Points scored
5. Random draw

Rules:
- Three-way (or larger) ties: recompute head-to-head using only matches among the tied teams. If still tied, continue to point differential, then points scored, then random draw.
- Forfeits count for wins and losses but are excluded from point differential and points scored.
- Optional per-game point differential cap (for example 7), off by default.
- When pool sizes differ, cross-pool seeds are ordered by pool position first, then win percentage, average point differential per game, average points per game, and the stored random draw (ascending). This rate-based comparison prevents extra opponents in larger pools from inflating totals.
- The standings screen shows the tiebreak reason so players can see why they ranked where they did.
- The random draw is stored once so it does not change when standings reload.

### 9.3 Knockout bracket

- Advancing teams are seeded from pool results with cross-pool seeding (pool A winner meets pool B runner-up) so same-pool rematches are avoided in round 1.
- When the number of advancing teams is not a power of 2, byes go to the top seeds. No play-in round.

## 10. Scoring

- Configurable per division, with an override per round: points to win, win by 2 or not, best of 1 or 3.
- Default: one game to 11, win by 2, with finals best of 3.
- Only final game scores are entered (one entry per game). No live point-by-point tracking in v1.
- Validation: the winning score must satisfy the points-to-win and win-by rules.
- A match can be marked "in progress" on a court so the TV shows who is playing where, without live points.

### 10.1 Forfeits, withdrawals, and corrections

- Forfeit records a configurable score (default 11-0) flagged as a forfeit.
- Withdrawal or no-show: the organizer marks the entry withdrawn. Remaining unplayed matches become forfeits for the opponent.
- Retirement mid-match: treated as a forfeit of that match, but the games already completed stay recorded.
- Score edits are allowed with a confirmation. If dependent matches are already played, show a warning listing the affected matches and require explicit confirmation before recomputing.
- Every change (score entry, edit, forfeit, withdrawal, unlock, pool move) is written to the audit log with before and after values and a timestamp.

## 11. Scheduling

- Three courts named Court 1 to Court 3 by default. The court list is editable and a court can be toggled unavailable mid-event. The scheduler then stops assigning matches to that court.
- Configurable per tournament, with defaults:
  - Minimum rest between a player's matches: 10 minutes.
  - Estimated match length: 20 minutes (one game to 11).
  - Changeover between matches on a court: 3 minutes.
- Next-up queue: when a court frees up, pick the next ready match by:
  1. Organizer-set division priority (lower number first).
  2. Longest-waiting pair.
  3. Respecting rest rules and avoiding any player already on a court, across all divisions.
- The organizer can manually override any assignment.
- Optional closing time: a warning banner shows the estimated finish time (based on remaining matches and the match estimate) when it exceeds the closing time.

## 12. Live page (TV and phones)

- Read-only page on the venue network.
- Updates via Server-Sent Events with automatic reconnect, falling back to a 5 second poll.
- On the TV it auto-rotates between standings, bracket, and the next-up queue, including which pairs are on which court.
- Draw view: while a draw is in progress, the TV page switches to a full-screen draw view that shows the roulette and the pool cards filling up in step with the organizer's screen, so players can watch their names being drawn. When the draw finishes it returns to the normal rotation. Only revealed steps are visible.

## 13. Outputs

- Printable PDFs: brackets, pool schedules (per court), score sheets, final results. IDink name and logo appear on printed output (configured in settings with a logo upload).
- Excel or CSV export of results.
- Certificates and fancy graphics are out of scope for v1.

## 14. Edge case catalog (test ownership noted per item)

- Odd or uneven numbers of pairs: balanced pools, byes in the bracket. Covered in Milestone 3 engine tests: [test_formats_and_draw.py](../backend/tests/engine/test_formats_and_draw.py), [test_bracket.py](../backend/tests/engine/test_bracket.py), and [test_properties.py](../backend/tests/engine/test_properties.py).
- Division with exactly 2 pairs: single match or best of 3, no pools. Covered in Milestone 3 engine tests: [test_formats_and_draw.py](../backend/tests/engine/test_formats_and_draw.py), [test_round_robin.py](../backend/tests/engine/test_round_robin.py), and [test_scoring.py](../backend/tests/engine/test_scoring.py).
- 3 pairs in a division: round robin of 3 matches. Covered in Milestone 3 engine tests: [test_round_robin.py](../backend/tests/engine/test_round_robin.py).
- Pools of different sizes feeding one bracket. Covered in Milestone 3 engine tests: [test_standings.py](../backend/tests/engine/test_standings.py) and [test_bracket.py](../backend/tests/engine/test_bracket.py).
- Non-power-of-2 advancing counts (for example 6, 10, 12) with byes to top seeds. Covered in Milestone 3 engine tests: [test_bracket.py](../backend/tests/engine/test_bracket.py) and [test_properties.py](../backend/tests/engine/test_properties.py).
- Two-way and three-way ties, circular head-to-head. Covered in Milestone 3 engine tests: [test_standings.py](../backend/tests/engine/test_standings.py).
- All forfeits in a pool. Covered in Milestone 3 engine tests: [test_standings.py](../backend/tests/engine/test_standings.py).
- A pair withdraws before pools are locked, after pools are locked, mid pool play, and mid knockout. Covered in Milestone 3 engine tests: [test_recompute.py](../backend/tests/engine/test_recompute.py) and [test_scoring.py](../backend/tests/engine/test_scoring.py); service lifecycle integration remains in Milestone 4.
- Score edited after the next round was generated. Covered in Milestone 3 engine tests: [test_recompute.py](../backend/tests/engine/test_recompute.py).
- Player in two divisions with overlapping match times. Covered by the Milestone 5 scheduler tests.
- A court toggled unavailable while a match is on it. Covered by the Milestone 5 scheduler tests.
- Power loss mid-match (state recovers from the last committed action). Covered by the Milestone 4 persistence/startup recovery test.
- Duplicate roster entries on CSV import. Covered by the Milestone 2 API CSV test in [test_setup_workflow.py](../backend/tests/api/test_setup_workflow.py).

## 15. Non-goals for v1

- Team draw, seeding, ratings, leaderboard.
- Consolation bracket, double elimination, play-in.
- Live point-by-point scoring.
- Email, waivers, waitlist, payment processing.
- Auto-update, phone-home, code signing.
- Filipino UI text (the translation layer is built, the translations are not).
- Integration with a booking system.

## 16. Assumptions to revisit while building

These were confirmed at the decision level but have implementation choices left open:
- Backend database layer is SQLAlchemy 2.0, sync routes, WAL mode (confirmed).
- Primary key style (integer vs UUID) is proposed in SCHEMA.md and can change before the first release. After the first release it is locked by migrations.
- The exact tiebreak treatment when pool sizes differ (section 9.2) must be pinned down in the engine tests before milestone 4.
