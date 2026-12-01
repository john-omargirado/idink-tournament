---
applyTo: "backend/app/api/**,backend/app/services/**"
---

# API and services rules

Read `docs/API.md` before adding or changing an endpoint, and `docs/SCHEMA.md` for the tables.

- Routers stay thin: validate input, call a service, return a Pydantic response model. No tournament logic in routers.
- Services load data, call `app.engine`, and save the results in a single transaction that commits before the response returns.
- Every organizer endpoint uses the shared auth dependency, applied at router level. Add a test that each write route returns 401 without a token.
- Public (LAN read-only) endpoints must use dedicated response models that exclude phone, notes, birth year, and audit data.
- Rule violations return 409 with the standard error shape `{ "error": { "code", "message", "details" } }`. Validation errors return 422. Missing or bad token returns 401.
- After any successful write that changes visible state, publish the matching server-sent event (`match_updated`, `standings_updated`, `queue_updated`, `court_updated`, `tournament_updated`, `draw_step`).
- Write an audit log entry for every score entry, edit, forfeit, withdrawal, unlock, pool move, draw start, redo, and PIN reset, with before and after values.
- Scheduling checks apply across all divisions: no player on two courts at once and no match inside a player's rest window. Return 409 and say which player is blocked and when they are free.
- Draw endpoints: never serialize `sequence_json`. Only `reveal-next` and `reveal-all` release steps. Add a test that a public client cannot see unrevealed placements.
- Use sync route functions and SQLAlchemy 2.0 style (`select()`, session per request).
