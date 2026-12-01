# IDink Tournament Manager: repository instructions

A local, installable pickleball tournament manager for IDink (three courts). Windows desktop install, FastAPI backend, Vue 3 frontend, SQLite database stored on the user's PC. Doubles only, pools into single elimination, plus round robin.

## Source of truth

The design lives in `docs/`: `SPEC.md` (rules and behavior), `SCHEMA.md` (tables), `API.md` (endpoints), `MILESTONES.md` (build order and checklists). Read the relevant section before writing code. If a request conflicts with the docs, say so and ask before changing behavior. If the docs need to change, propose the doc edit first.

## How to work

- Work on one milestone at a time, in the order in `docs/MILESTONES.md`. Do not build features from later milestones.
- Before writing code for a task, give a short plan: files to create or change, and tests to add. Wait for approval on anything larger than a small change.
- Make small, reviewable changes. After finishing, list which checklist items are done and which are not.
- Write tests with the code. Never claim something works without saying how it was tested.
- Do not add features, libraries, or settings that are not in the docs. Check `docs/SPEC.md` section 15 (non-goals) before adding anything.

## Stack (do not swap without asking)

- Backend: Python, FastAPI with sync routes, SQLAlchemy 2.0, Pydantic, Alembic, SQLite in WAL mode with foreign keys on.
- Frontend: Vue 3, Vite, TypeScript, Pinia, Vue Router, Tailwind. English only, but all user-visible text goes through the translation layer.
- Packaging: PyInstaller for the backend bundle, Inno Setup for the Windows installer.
- Tests: pytest for backend, Vitest for frontend.

## Architecture rules

- Tournament logic (draw, pools, standings, tiebreakers, bracket, byes, scheduling) lives only in `backend/app/engine/`. It is pure Python and must not import FastAPI, SQLAlchemy, models, or services.
- Routers are thin: validate input, call a service, return a response model. Services load data, call the engine, and save results in one transaction.
- Every write commits immediately. No "save" step and no state held only in memory.
- Every organizer write endpoint uses the shared auth dependency. Read-only access for LAN viewers is enforced on the server, never only by hiding buttons.
- Public endpoints use response models that exclude phone, notes, birth year, and audit data.
- Every change that affects results or setup writes an audit log entry.

## Data safety (most important rule)

- User data lives in `%APPDATA%`, never in the install folder.
- Every schema change is an Alembic migration. Migrations only add or transform data and never drop user data without copying it first. Use Alembic batch mode for SQLite changes.
- Every migration needs a fixture database from the previous release and an automated upgrade test.
- Startup order is: check schema version, back up, migrate, serve. A failed migration restores the backup and keeps the old data. An older app must refuse to open a newer database.

## Hidden draw results

The roulette draw is decided by the server before it is shown. Unrevealed pair order and pool placements must never be sent to any browser. Only `reveal-next` and `reveal-all` release steps, one at a time.

## Style

- Python: type hints everywhere, dataclasses or Pydantic models for data, small functions, no global state. Use `random.Random(seed)` for anything random so results are reproducible in tests, and pass the current time in rather than calling the clock inside the engine.
- TypeScript: `<script setup lang="ts">`, no `any`, API calls only through the `api/` module, never directly in components.
- Do not use em dashes in code comments, docs, or UI text.
- Keep comments short and explain why, not what.
