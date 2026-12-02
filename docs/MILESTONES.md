# IDink Tournament Manager: MILESTONES

Companion to SPEC.md, SCHEMA.md, and API.md. Each milestone is shippable on its own. Milestones 1 to 5 are the minimum needed to run a real IDink event. Milestones 6 and 7 can follow if the first event is close.

Working rule: finish and test one milestone before starting the next. Write the engine tests before the UI that depends on them.

## Repository layout (suggested)

```
idink-tournament/
  backend/
    app/
      api/            # thin routers
      engine/         # pure Python tournament logic, no db or FastAPI imports
      models/         # SQLAlchemy models
      services/       # orchestration: load, call engine, save
      migrations/     # Alembic
    tests/
      engine/
      api/
      migrations/
      fixtures/       # one real database file per released version
  frontend/           # Vue 3, Vite, TypeScript
  installer/          # PyInstaller spec, Inno Setup script
  docs/               # SPEC.md, SCHEMA.md, API.md, MILESTONES.md, CHANGELOG.md
```

## Milestone 1: Skeleton, installer, and update safety

Goal: prove that the app installs, runs, updates, and never loses data before any tournament feature exists.

- [ ] FastAPI app serves a placeholder Vue page and opens the default browser on launch.
- [ ] Fixed default port with automatic fallback to a free port.
- [ ] SQLite in `%APPDATA%`, WAL mode, foreign keys on.
- [ ] Alembic set up with `0001_initial` containing `app_meta` and `setting` only for now.
- [ ] `schema_version` stored and checked at startup: older app refuses a newer database with a clear message.
- [ ] Startup sequence: check version, backup, migrate, serve.
- [ ] Automatic restore of the pre-update backup if a migration fails, with a plain error message.
- [ ] Backup folder, backup at start, keep last 20 automatic snapshots.
- [ ] About screen with version and bundled changelog.
- [ ] PyInstaller build produces a working executable.
- [ ] Inno Setup installer installs to the program folder and never touches `%APPDATA%` data.
- [ ] Dummy migration `0002` plus a fixture database from the version with only `0001`; automated upgrade test passes.
- [ ] Manual test: install v0.1.0, add a setting, install v0.2.0 on top, confirm the setting is still there.
- [ ] Release process documented: version bump, run all tests, build, create the GitHub Release (private repo), hand over installer.

Done when: an installer built from the repo installs on a clean Windows machine, updates over an older install, and the data from the older install is intact.

## Milestone 2: Roster and tournament setup

- [x] Migration adds `player`, `skill_level`, `tournament`, `court`, `division`, `division_round_rule`, `entry`, `entry_player`, and `audit_log`.
- [x] Organizer PIN setup, login, logout, and recovery code (hashed PIN, 12 hour session).
- [x] Server-side auth dependency on all write and settings routes, with a test per route.
- [x] Roster CRUD with search, anonymizing delete, and the player fields from SPEC section 6.
- [x] CSV import: template download, preview with errors and duplicate detection, commit. Duplicate-entry coverage is in [test_setup_workflow.py](../backend/tests/api/test_setup_workflow.py).
- [x] Tournament create, duplicate (settings and divisions only), activate (one active at a time).
- [x] Court list editing.
- [x] Division create and edit with gender group, skill level, scoring defaults, priority, format suggestion by entry count, third place toggle, optional diff cap.
- [x] Entries: add pair by roster search, paid flag, replace a partner before lock, remove before lock.
- [x] Validation: two players per entry, no player twice in one division.
- [x] Audit setup and authentication changes with before/after values using the `audit_log` table.
- [x] Translation layer in the Vue app with English strings.
- [x] New migration has a fixture upgrade test from the previous schema version.

Done when: the organizer can create a tournament with several divisions and enter pairs from the roster, and everything survives an app restart and an update.

## Milestone 3: Tournament engine (tested before any UI)

All logic in `engine/`, pure Python, no database imports. Test with plain inputs and outputs.

- [x] Draw sequence generation: fix pool sizes (differ by at most 1, larger pools first), shuffle the pair order with a seed, then pick each pair's pool at random among pools with space left, weighted by remaining space. Produces an ordered list of steps. Deterministic for a given seed, always balanced, and every pair appears exactly once. Tests: sizes are always valid for 6 to 16 pairs and 2 to 4 pools, and over many seeds every balanced split comes up with roughly equal frequency.
- [x] Balanced pool sizing (sizes differ by at most 1) for any entry count from 2 to 16.
- [x] Format suggestion for fewer than 2, 2 to 5, and 6 or more entries.
- [x] Default pool count targets pools of 4 with a minimum of 3; callers can override it.
- [x] Round robin match generation (for 2 to 5 pairs, and inside pools).
- [x] Pool standings: wins, head-to-head, point differential, points scored, random draw.
- [x] Three-way and larger ties recomputed using only matches among tied teams, with circular head-to-head cases tested.
- [x] Forfeit handling in standings (counts for wins and losses, excluded from differential and points scored).
- [x] Optional per-game differential cap.
- [x] Uneven pool comparison documented in SPEC section 9.2 and tested using rate-based cross-pool seeding.
- [x] Tiebreak reason strings produced for display.
- [x] Knockout generation: cross-pool seeding from pool results, byes to top seeds for non-power-of-2 sizes, optional third place match.
- [x] Rule resolution for scoring: final, then round, then stage, then division default.
- [x] Score validation (points to win, win by, best of).
- [x] Downstream recompute: given a changed result, list affected matches and recompute feeds.
- [x] Engine-owned edge cases from SPEC section 14 have tests; integration cases are assigned to their milestone below.
- [x] Deterministic property-style tests with fixed seeds: for many entry counts and generated results, the engine never produces an invalid structure (every entry appears once, no match against itself, bracket feeds valid).

Done when: the engine test suite covers its engine-owned edge cases and passes; persistence and scheduling cases have test ownership assigned to their milestones.

Edge cases outside the engine are tested with their owning milestone: power-loss
recovery in Milestone 4; cross-division player overlap and a court becoming
unavailable during a match in Milestone 5. Duplicate CSV entries are covered
in Milestone 2.

## Milestone 4: Match flow, standings, and advancement

- [x] Migration adds `pool`, `pool_entry`, `match`, and `game`.
- [x] Draw backend: `draw_draft` table, start, reveal-next, reveal-all, restart, adjust, and lock (save pools and generate matches). Progress commits on every reveal, so a crash mid-draw resumes at the same step with the same result.
- [x] Roulette draw screen in Vue: the next pair is announced, the wheel spins through the pool names (full pools dimmed and skipped), slows down, lands on a pool, and the pair animates into that pool's card. Next, Auto, speed (normal, fast), pause, skip animation, reveal all, and reduced-motion fallback.
- [x] Optional draw sound toggle (off by default).
- [x] Draw-next-division shortcut follows division priority.
- [x] After the reveal: keep and lock, redo (confirmation), or adjust pairs between pools with validation. Audit log entries for the seed, redo, and adjustments.
- [x] Test that unrevealed placements are never returned by the organizer draw endpoints. The public draw endpoint and its test are Milestone 6.
- [x] Unlock before any score, with confirmation; late entries into unstarted divisions require confirmation and reset only that division for a full redraw.
- [x] Score entry (final game scores), winner advancement, and standings responses.
- [x] Forfeit, withdrawal, and retirement flows.
- [x] Score edit with preview of affected matches and explicit confirmation to recompute.
- [x] Knockout generation after pool play ends.
- [x] Audit log records match-flow and draw changes; organizer audit screen.
- [x] Every write commits immediately; test by killing the process mid-session and reopening (SPEC section 14 power-loss case).
- [x] Automatic snapshots every 30 minutes while a tournament is in progress, using SQLite backup and retaining 20.
- [x] Add a no-op event publisher interface and publish after successful match-flow writes commit.
- [x] Division screens in Vue: pools, standings with tiebreak reasons, bracket, match list, scoring and score-edit preview/confirmation, forfeits, withdrawals, and retirements; round-robin lock and knockout generation actions.
- [x] Migration fixture test for the new migration.

Milestone 4A covers the backend items above. Milestone 4B covers the organizer
roulette draw screen and shared app branding. Division match, standings,
bracket, scoring, and audit screens are now implemented. The public draw
endpoint remains planned.

Done when: a full tournament can be run from registration to a champion for every division using only the UI, and results survive a forced shutdown.

## Milestone 5: Court scheduling and next-up queue

- [x] Courts toggleable unavailable mid-event without clearing an active match.
- [x] Per-tournament rest, match length, and changeover settings used by the scheduler.
- [x] Next-up queue ordered by division priority, then longest waiting, respecting rest and court conflicts across all divisions.
- [x] Reasons shown for why a ready match is waiting (player resting, no court free).
- [x] Assign next match to a free court, and manual override.
- [x] "In progress" marker on a court.
- [x] Optional closing time with estimated finish warning.
- [x] Scheduler tests: multi-division player with overlapping match times (SPEC section 14), court taken out of service mid-match (SPEC section 14), all courts busy, rest window edge cases.
- [x] Organizer court board screen in Vue.

Done when: three courts can be driven for a full multi-division event from the queue without scheduling conflicts.

## Milestone 6: Live TV and phone page

- [ ] Public read-only endpoints with response models that hide private data.
- [ ] Server-Sent Events stream with automatic reconnect, plus a 5 second poll fallback.
- [ ] LAN listening with a setting to turn LAN access off.
- [ ] TV view that auto-rotates between standings, bracket, and next-up queue, with court status.
- [ ] TV draw view: full-screen roulette and pool cards that follow the organizer's reveals through the `draw_step` event, returning to the normal rotation when the draw finishes.
- [ ] Phone view for finding a pair's next match.
- [ ] Test from another device on the venue network.

Done when: a TV and a phone on the venue Wi-Fi show live updates within a few seconds of a score being entered.

## Milestone 7: Printing, exports, and restore tools

- [ ] IDink name and logo in settings.
- [ ] PDFs: bracket, pool schedule per court, score sheets, final results.
- [ ] Excel and CSV results export.
- [ ] Manual backup now, list, export, and restore in the UI (restore makes a safety backup first).
- [ ] Player profile page with lifetime win-loss and tournament results.
- [ ] "Duplicate as new tournament" finished and tested.
- [ ] Sample data generator in development builds only (excluded from the installer).

Done when: staff can print everything needed for a physical event, and a dead PC can be recovered from an exported backup on a new machine.

## Release checklist (every version)

- [ ] All engine, API, and migration tests pass, including the upgrade test from every fixture.
- [ ] Add a new fixture database for the version about to ship.
- [ ] Update CHANGELOG.md and bump the semantic version.
- [ ] Build the frontend, the PyInstaller executable, and the Inno Setup installer.
- [ ] Install over the previous installer on a clean test machine and confirm old data is intact.
- [ ] Create a GitHub Release in the private repo, then hand the installer to IDink by shared link or USB.

## Risks to watch

- Tiebreak treatment with uneven pools (decide in milestone 3 before UI work).
- Migration mistakes on SQLite alters (always use batch mode and the fixture upgrade test).
- Windows SmartScreen warning on the unsigned installer (give staff written instructions).
- Power loss at the venue (commit on every action, automatic snapshots).
