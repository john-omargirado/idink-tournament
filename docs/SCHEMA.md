# IDink Tournament Manager: SCHEMA

Companion to SPEC.md. This is the proposed SQLite schema (SQLAlchemy 2.0 models plus Alembic migrations). Treat it as the starting point for migration 0001. Once a version is released, changes only happen through new migrations.

Conventions:
- Primary keys: integer autoincrement `id` (proposed; see SPEC section 16).
- Timestamps: UTC ISO strings in `created_at` and `updated_at`.
- Booleans: integer 0 or 1.
- JSON columns store small settings blobs only (never core relational data).
- Foreign keys are enforced (`PRAGMA foreign_keys=ON`). Database runs in WAL mode.
- Standings, bracket positions, and rankings are derived by the engine from matches and games, not stored, except where noted.

## Entity overview

```
player ---< entry_player >--- entry >--- division >--- tournament
                                 |            |
                                 |            +---< pool >---< pool_entry >--- entry
                                 |            +---< match >---< game
                                 +------------------^   (entry_a, entry_b, winner)
court (per tournament) ---< match
audit_log (references anything by type and id)
app_meta, setting
```

## Tables

### app_meta
Key/value rows for the app itself.

| column | type | notes |
|---|---|---|
| key | text PK | `schema_version`, `app_version_last_run`, `created_at`, `pin_hash`, `recovery_code_hash` |
| value | text | |

Alembic also keeps its own `alembic_version` table. `schema_version` here is the human-readable app schema level checked at startup (older app against newer database is refused).

### setting
Global settings.

| column | type | notes |
|---|---|---|
| key | text PK | `lan_access_enabled`, `venue_name`, `logo_path`, `default_rest_minutes`, `default_match_minutes`, `default_changeover_minutes` |
| value | text | |

### player
Permanent roster.

| column | type | notes |
|---|---|---|
| id | integer PK | |
| first_name | text not null | anonymized to `Deleted` on delete |
| last_name | text not null | anonymized to `Player` on delete |
| nickname | text null | |
| gender | text not null | `male`, `female` |
| skill_level | text not null | matches a configured level key (for example `novice`, `low_intermediate`) |
| phone | text null | never exposed on public endpoints |
| birth_year | integer null | |
| notes | text null | |
| is_anonymized | integer default 0 | |
| anonymized_at | text null | |
| created_at, updated_at | text | |

Index: `(last_name, first_name)` for roster search.

### skill_level
Configurable list of levels so divisions and players share one vocabulary.

| column | type | notes |
|---|---|---|
| key | text PK | for example `beginner`, `novice`, `low_intermediate`, `intermediate`, `advanced` |
| label | text not null | display name |
| sort_order | integer not null | |

### tournament

| column | type | notes |
|---|---|---|
| id | integer PK | |
| name | text not null | |
| start_date | text null | |
| end_date | text null | |
| status | text not null | `draft`, `registration`, `locked`, `in_progress`, `completed`, `archived` |
| is_active | integer default 0 | at most one row with 1 (enforce with a partial unique index) |
| rest_minutes | integer not null | default from settings |
| match_minutes | integer not null | |
| changeover_minutes | integer not null | |
| closing_time | text null | optional, for the finish warning |
| created_at, updated_at | text | |

Partial unique index: `UNIQUE(is_active) WHERE is_active = 1`.

### court

| column | type | notes |
|---|---|---|
| id | integer PK | |
| tournament_id | integer FK | |
| name | text not null | `Court 1` |
| sort_order | integer | |
| is_available | integer default 1 | toggled off mid-event |

### division

| column | type | notes |
|---|---|---|
| id | integer PK | |
| tournament_id | integer FK | |
| name | text not null | `Novice Men` |
| gender_group | text not null | `men`, `women`, `mixed` |
| skill_level | text FK to skill_level.key | |
| age_min, age_max | integer null | optional age grouping |
| format | text not null | `round_robin`, `pools_knockout` (suggested by entry count, overridable) |
| status | text not null | `setup`, `locked`, `pool_play`, `knockout`, `completed` |
| priority | integer not null | scheduler priority, lower first |
| advance_per_pool | integer default 2 | |
| third_place_match | integer default 0 | |
| points_to_win | integer default 11 | default for pool play |
| win_by | integer default 2 | |
| best_of | integer default 1 | default for pool play |
| diff_cap | integer null | per-game differential cap, null means off |
| forfeit_score_winner | integer default 11 | |
| forfeit_score_loser | integer default 0 | |
| created_at, updated_at | text | |

### division_round_rule
Per-round scoring override.

| column | type | notes |
|---|---|---|
| id | integer PK | |
| division_id | integer FK | |
| stage | text | `pool`, `knockout`, `third_place` |
| round_number | integer null | null means the whole stage; for knockout, round 1 is the first round |
| is_final | integer default 0 | marks the final |
| points_to_win | integer | |
| win_by | integer | |
| best_of | integer | |

Resolution order when scoring a match: final flag, then specific round, then stage, then division default.

### entry
A pair in one division.

| column | type | notes |
|---|---|---|
| id | integer PK | |
| division_id | integer FK | |
| display_name | text | derived label like `Santos / Reyes`, regenerated when players change |
| paid | integer default 0 | |
| status | text not null | `active`, `withdrawn`, `disqualified` |
| withdrawn_at | text null | |
| random_tiebreak | real null | stored once so random draws are stable |
| created_at, updated_at | text | |

### entry_player
Exactly two rows per entry.

| column | type | notes |
|---|---|---|
| entry_id | integer FK | |
| player_id | integer FK | |
| slot | integer | 1 or 2 |

Primary key `(entry_id, slot)`. Unique `(entry_id, player_id)`. Index on `player_id` for profile history and the scheduler's per-player conflict checks. A player may appear in entries of several divisions in the same tournament, but not twice in the same division (enforced in the service layer).

### pool

| column | type | notes |
|---|---|---|
| id | integer PK | |
| division_id | integer FK | |
| name | text | `Pool A` |
| sort_order | integer | |

### pool_entry

| column | type | notes |
|---|---|---|
| pool_id | integer FK | |
| entry_id | integer FK | |

Primary key `(pool_id, entry_id)`. An entry belongs to at most one pool (unique on `entry_id`).

### draw_draft
The roulette draw for one division, stored so it survives a crash and so the result is fixed before the reveal.

| column | type | notes |
|---|---|---|
| id | integer PK | |
| division_id | integer FK | |
| seed | text not null | random seed used to shuffle, kept for reproducibility |
| pool_count | integer not null | |
| pool_sizes_json | text not null | fixed pool sizes, larger pools first, for example `[4, 3]` |
| sequence_json | text not null | ordered list of `{step, entry_id, pool_index}`: the shuffled pair order, and the pool each pair lands on (chosen at random among pools with space left, weighted by remaining space); never returned by public endpoints and only revealed one step at a time |
| revealed_count | integer not null default 0 | steps already revealed |
| adjusted_pools_json | text null | pool membership after drag adjustments, null until the organizer adjusts |
| status | text not null | `in_progress`, `complete`, `locked`, `discarded` |
| created_at, updated_at | text | |

Partial unique index: one open draft per division, `UNIQUE(division_id) WHERE status IN ('in_progress', 'complete')`. When the organizer locks the division, the final pool membership (from `sequence_json` or `adjusted_pools_json`) is written to `pool` and `pool_entry`, and the draft is set to `locked`. A redo sets the old draft to `discarded` and creates a new one.

### match
One row per scheduled match in pool play, knockout, or third place.

| column | type | notes |
|---|---|---|
| id | integer PK | |
| division_id | integer FK | |
| stage | text not null | `pool`, `knockout`, `third_place` |
| pool_id | integer FK null | set for pool matches |
| round_number | integer not null | |
| position | integer not null | position in the round or pool order |
| entry_a_id | integer FK null | null until known (knockout feeds) |
| entry_b_id | integer FK null | null for a bye |
| source_a_match_id | integer FK null | knockout: the match whose result feeds slot A |
| source_a_kind | text null | `winner` or `loser` |
| source_b_match_id | integer FK null | |
| source_b_kind | text null | |
| is_bye | integer default 0 | |
| status | text not null | `pending` (waiting for entries), `ready`, `in_progress`, `completed`, `forfeited` |
| court_id | integer FK null | current or last court |
| ready_at | text null | when both sides became known and free, used for longest-waiting ordering |
| started_at | text null | |
| completed_at | text null | |
| winner_entry_id | integer FK null | |
| forfeit_by_entry_id | integer FK null | |
| created_at, updated_at | text | |

Indexes: `(division_id, stage, round_number)`, `(status)`, `(court_id)`.

### game
One row per game within a match.

| column | type | notes |
|---|---|---|
| id | integer PK | |
| match_id | integer FK | |
| game_number | integer | 1 to 3 |
| score_a | integer not null | |
| score_b | integer not null | |
| is_forfeit | integer default 0 | forfeit scores are excluded from point differential and points scored |

Unique `(match_id, game_number)`.

### audit_log

| column | type | notes |
|---|---|---|
| id | integer PK | |
| occurred_at | text not null | |
| action | text not null | `score_entered`, `score_edited`, `forfeit`, `withdrawal`, `pool_moved`, `tournament_unlocked`, `entry_added`, `entry_replaced`, `pin_reset`, `restore`, etc. |
| entity_type | text | `match`, `entry`, `division`, `tournament`, `player` |
| entity_id | integer null | |
| tournament_id | integer null | |
| before_json | text null | |
| after_json | text null | |
| note | text null | |

Created in Milestone 2 so setup and authentication changes can be audited.
Milestone 4 adds match-flow events to the same table. Append only. Never
updated or deleted by the app.

## Derived data (computed by the engine, not stored)

- Pool standings and tiebreak reasons.
- Pool and bracket structure beyond the generated match rows.
- Estimated finish time and next-up ordering.
- Player lifetime stats and profile results (query matches, games, and entry_player).

## Constraints the service layer must enforce

- Exactly two players per entry, and no player twice in the same division.
- No player on two courts at once, and no match started inside a player's rest window, across all divisions.
- Pool sizes differ by at most 1.
- Only one active tournament.
- Unlock only when no match in the tournament has a score.
- Game scores satisfy the division or round rule (points to win, win by).

## Migration notes

- Migration `0001_initial` creates only `app_meta` and `setting`, and inserts
  `schema_version = 1`.
- Migration `0002_dummy` advances the schema version to 2 for the Milestone 1
  upgrade test.
- Migration `0003_setup` creates the roster, skill-level, tournament, court,
  division, entry, and audit-log tables, seeds the initial skill levels, and
  advances `schema_version` to 3.
- Migration `0004_match_flow` adds `pool`, `pool_entry`, `draw_draft`,
  `match`, and `game`, then advances `schema_version` to 4. The `audit_log`
  table from `0003_setup` is reused for match-flow records.
- Every later migration bumps `schema_version`, uses batch mode for SQLite
  alters, and has a matching fixture database from the previous schema version
  in `tests/fixtures/`.
- Never drop or rename a column that contains user data in a single step. Add the new column, copy data, and drop the old one in a later release if at all.
