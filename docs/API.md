# IDink Tournament Manager: API

Companion to SPEC.md and SCHEMA.md. Base path: `/api`. JSON in and out. The built Vue app is served at `/`.

## Access levels

- **Public (LAN, read-only):** no token. Only returns data safe for the TV and phones (no phone numbers, no notes, no audit log). Can be disabled entirely by the `lan_access_enabled` setting, in which case only requests from the local machine are served.
- **Organizer:** requires the session token from `POST /api/auth/login` (header `Authorization: Bearer <token>`). Every write endpoint and every settings endpoint uses one shared auth dependency, so read-only is enforced on the server.

Errors use one shape: `{ "error": { "code": "string", "message": "string", "details": {} } }`. Use 409 for rule violations (for example a rest-time conflict), 422 for validation, 401 for missing or bad token.

## Auth

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/auth/status` | public | Whether first-time setup is done |
| POST | `/auth/setup` | first run only | Set the PIN, returns a one-time recovery code |
| POST | `/auth/login` | public | PIN in, session token out (valid until the browser closes or 12 hours) |
| POST | `/auth/logout` | organizer | Invalidate the token |
| POST | `/auth/recover` | public | Recovery code plus new PIN |

## System

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/system/about` | public | App version, schema version, changelog |
| GET | `/system/health` | public | Liveness check |
| GET | `/system/settings` | organizer | Read settings |
| PUT | `/system/settings` | organizer | Update settings (venue name, defaults, LAN access) |
| POST | `/system/logo` | organizer | Upload logo |
| POST | `/system/backups` | organizer | Create a backup now |
| GET | `/system/backups` | organizer | List backups |
| POST | `/system/backups/{name}/restore` | organizer | Restore a backup (makes a safety backup first) |
| GET | `/system/export` | organizer | Download the full database export |

## Skill levels

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/skill-levels` | organizer | List levels |
| PUT | `/skill-levels` | organizer | Replace the ordered list |

## Players (roster)

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/players?q=&skill=&gender=&page=` | organizer | Search and list |
| POST | `/players` | organizer | Create |
| GET | `/players/{id}` | organizer | Detail |
| PATCH | `/players/{id}` | organizer | Update |
| DELETE | `/players/{id}` | organizer | Anonymize (keeps results) |
| GET | `/players/{id}/profile` | organizer | Lifetime win-loss and tournament results |
| POST | `/players/import/preview` | organizer | Upload CSV, returns rows, errors, and duplicate matches |
| POST | `/players/import/commit` | organizer | Apply a previewed import |
| GET | `/players/import/template` | organizer | Download the CSV template |

## Tournaments

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/tournaments` | organizer | List (draft, active, completed, archived) |
| POST | `/tournaments` | organizer | Create |
| POST | `/tournaments/{id}/duplicate` | organizer | Copy settings and divisions only |
| GET | `/tournaments/{id}` | organizer | Detail |
| PATCH | `/tournaments/{id}` | organizer | Update name, dates, timing defaults, closing time |
| POST | `/tournaments/{id}/activate` | organizer | Make it the active tournament (fails if another is active) |
| POST | `/tournaments/{id}/start` | organizer | Move to in progress |
| POST | `/tournaments/{id}/unlock` | organizer | Discard draw, allowed only before any match is scored |
| POST | `/tournaments/{id}/complete` | organizer | Mark completed |
| POST | `/tournaments/{id}/archive` | organizer | Archive |
| GET | `/tournaments/{id}/courts` | organizer | List courts |
| PUT | `/tournaments/{id}/courts` | organizer | Replace court list |
| PATCH | `/courts/{id}` | organizer | Toggle `is_available` mid-event |

## Divisions

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/tournaments/{id}/divisions` | organizer | List |
| POST | `/tournaments/{id}/divisions` | organizer | Create |
| PATCH | `/divisions/{id}` | organizer | Update (name, format, priority, scoring defaults, third place, cap) |
| DELETE | `/divisions/{id}` | organizer | Remove (only while no entries or matches) |
| GET | `/divisions/{id}/format-suggestion` | organizer | Suggested format from entry count |
| GET | `/divisions/{id}/round-rules` | organizer | Per-round scoring overrides |
| PUT | `/divisions/{id}/round-rules` | organizer | Replace overrides |

## Entries (pairs)

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/divisions/{id}/entries` | organizer | List pairs |
| POST | `/divisions/{id}/entries` | organizer | Add a pair (`player_ids: [a, b]`). In a locked but unstarted division, late entry requires `confirm: true`; this discards that division's draw and results setup and returns it to setup for a full redraw |
| PATCH | `/entries/{id}` | organizer | Paid flag, display name |
| POST | `/entries/{id}/replace-player` | organizer | Swap a partner before lock |
| POST | `/entries/{id}/withdraw` | organizer | Withdraw, remaining unplayed matches become forfeits |
| DELETE | `/entries/{id}` | organizer | Remove before lock |

## Draw (pools and bracket)

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/divisions/{id}/draw/start` | organizer | Create the draw: fix pool sizes, shuffle the pair order with a stored seed, choose each pair's pool at random among pools with space (weighted by remaining space), store hidden. Returns draft id, pool names, and pool sizes (no pair order and no placements) |
| GET | `/divisions/{id}/draw` | organizer | Current draw state: revealed steps so far, pool cards with sizes and how full they are, number of pairs still to draw. Used to resume after a refresh or power loss |
| POST | `/divisions/{id}/draw/reveal-next` | organizer | Atomically reveal one step: returns `{step, entry, pool_index, pool_name, open_pools}`. A concurrent call cannot reveal the same step twice; a call after completion returns 409. Increments `revealed_count`, publishes `draw_step` after commit |
| POST | `/divisions/{id}/draw/reveal-all` | organizer | Reveal every remaining step at once (instant draw) |
| POST | `/divisions/{id}/draw/restart` | organizer | Discard the current draw and create a new one with a new seed (requires `confirm: true`, logged) |
| PUT | `/divisions/{id}/draw/adjust` | organizer | After the reveal is complete, submit drag adjustments, validates pool sizes differ by at most 1, returns the validated pools |
| GET | `/public/divisions/{id}/draw` | public | Revealed steps only, pool names and sizes, and pool cards with placed pairs. Never includes the pairs still to be drawn in order. Used by the TV draw view |
| POST | `/divisions/{id}/lock` | organizer | Save pools, assign each entry's stored random tiebreak value once, and generate ready pool matches (or round robin) |
| POST | `/divisions/{id}/knockout/generate` | organizer | After pool play, seed from pool results, generate the bracket with byes and optional third place |
| GET | `/divisions/{id}/pools` | public | Pools and members; empty until the division is locked |
| GET | `/divisions/{id}/standings` | public | Standings with tiebreak reasons; empty until the division is locked |
| GET | `/divisions/{id}/bracket` | public | Bracket rounds and matches; empty until the division is locked |

## Matches and scoring

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/divisions/{id}/matches?stage=&status=` | public | List matches |
| GET | `/matches/{id}` | public | Detail |
| POST | `/matches/{id}/start` | organizer | Mark in progress on an available court (`court_id`); validates court and player availability |
| POST | `/matches/{id}/score` | organizer | Enter final game scores `{games: [{a, b}, ...]}`, validates the rule, advances winners |
| POST | `/matches/{id}/edit-score/preview` | organizer | Returns the list of dependent matches that would change |
| PUT | `/matches/{id}/score` | organizer | Apply an edit, requires `confirm_recompute: true` when dependents exist |
| POST | `/matches/{id}/forfeit` | organizer | Forfeit by entry (uses the division forfeit score) |
| POST | `/matches/{id}/retire` | organizer | Retire a pair during a match, preserving completed game scores and forfeiting the current match |
| POST | `/divisions/{id}/unlock` | organizer | With `confirm: true`, discard pools, matches, and draw before any match in the tournament has started or been scored |

## Scheduling

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/tournaments/{id}/queue` | public | Next-up queue in order, with the reason a match is waiting (rest, court busy) |
| POST | `/tournaments/{id}/queue/assign` | organizer | Assign next ready match to a free court (or a given court) |
| PUT | `/matches/{id}/court` | organizer | Manual override of court assignment |
| PATCH | `/courts/{id}` | organizer | Toggle an existing court's availability without clearing an active match |
| GET | `/tournaments/{id}/schedule/estimate` | public | Estimated finish time and warning flag against closing time |
| GET | `/tournaments/{id}/courts/status` | public | Who is on each court now |

Queue responses include each ready match, division priority, assignment
eligibility, waiting reason, and (when applicable) the blocked player's display
name and estimated availability. Court status identifies unavailable, available,
changeover, assigned, and in-progress courts. The finish estimate uses parallel
waves across available courts and is `null` when matches remain but no court is
available.

## Live page and events

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/public/live` | public | Snapshot: active tournament, divisions, standings, brackets, queue, courts. Used as the 5 second poll fallback |
| GET | `/public/events` | public | Server-Sent Events stream. Event types: `match_updated`, `standings_updated`, `queue_updated`, `court_updated`, `tournament_updated`, `draw_step` (a division's draw advanced or was restarted). Payload is a small id plus a type so the page refetches the snapshot |

## Outputs

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/tournaments/{id}/print/bracket.pdf?division=` | organizer | Bracket PDF |
| GET | `/tournaments/{id}/print/pool-schedule.pdf?division=` | organizer | Pool schedule per court |
| GET | `/tournaments/{id}/print/score-sheets.pdf?division=` | organizer | Blank or prefilled score sheets |
| GET | `/tournaments/{id}/print/results.pdf` | organizer | Final results |
| GET | `/tournaments/{id}/export/results.xlsx` | organizer | Excel export (CSV via `?format=csv`) |

## Audit

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/tournaments/{id}/audit?entity_type=&entity_id=&page=` | organizer | Read the audit log |

## Behavior rules the API must follow

- Every write runs in one database transaction and commits before the response returns. After any successful write, publish the matching server-sent event. The current backend publisher is a no-op interface for Milestone 6 integration.
- Writes that change match results call the engine to recompute standings and bracket feeds, then save all changed rows in the same transaction.
- Scheduling endpoints reject (409) a match that conflicts with a player's current court or rest window, across all divisions, and say which player and when they are free.
- The auth dependency is applied at the router level for every organizer endpoint, with tests that confirm each write path returns 401 without a token.
- Public endpoints go through response models that exclude phone, notes, birth year, and audit data.
- Unrevealed draw results never leave the server. `sequence_json` is never serialized in any response. Only `reveal-next` and `reveal-all` release steps, and the public draw endpoint returns revealed steps only. Add a test that a LAN client cannot see unrevealed placements.
- While a tournament is in progress, create automatic SQLite-backup-API snapshots every 30 minutes and retain only the latest 20 automatic snapshots.
- Startup order: acquire the data folder, check schema version, back up, migrate, then serve. Fail with a plain message if any step fails.
