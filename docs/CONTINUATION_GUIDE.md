# Project continuation guide

Use this guide to resume work on the IDink Tournament Manager in a new Copilot
chat or after a context reset. Work from the repository root.

## Project sources of truth

Read these before changing behavior:

- [MILESTONES.md](./MILESTONES.md): build order and checklist.
- [SPEC.md](./SPEC.md): product behavior and non-goals.
- [SCHEMA.md](./SCHEMA.md): database tables.
- [API.md](./API.md): endpoint contracts.

Follow the applicable instructions in `.github/instructions/`. Work on one
milestone at a time. Before a substantial implementation, give the user a
short plan with files and tests, then wait for approval. Add focused tests and
run the smallest relevant test suite before reporting completion.

## Current project status

- Milestone 4A backend match flow is implemented.
- Milestone 4B organizer draw screen and shared branding are implemented and
  pushed in commit `1593661` on `master`.
- The optional draw sound toggle, division match/standings/bracket screens,
  and organizer audit screen are implemented.
- Milestone 5, Court scheduling and next-up queue, is implemented and its
  checklist is complete.
- Milestones 6 and 7 remain later work.
- The test application bundle and per-user Inno Setup installer are built.
  See [TEST_INSTALLER_GUIDE.md](./TEST_INSTALLER_GUIDE.md).

## Approved Milestone 5 approach

Keep scheduler rules pure in `backend/app/engine/`; do not import database or
web framework code there. Use the existing tournament timing, court
availability, and match assignment/timestamp fields; verify before proposing
any migration.

The finish estimate groups remaining matches into parallel waves across
available courts, uses the configured match and changeover durations, and
reports no estimate when no court is available. A match already in progress is
preserved if its court is toggled unavailable, while new assignments to that
court are prevented. Scheduling conflicts are enforced by the server.

Validation completed:

- `python -m pytest backend/tests -q`: 212 passed.
- `npm --prefix frontend test`: 25 passed.
- `npm --prefix frontend run build`: passed.
- `python -m PyInstaller --noconfirm --clean backend/idink_tournament.spec`:
  produced `dist/IDinkTournament.exe`.
- The per-user Inno Setup installer was compiled to
  `dist/installer/IDinkTournament-Setup-0.1.0.exe`.

## Useful commands

Run from the repository root:

```powershell
npm --prefix frontend test
npm --prefix frontend run build
python -m pytest backend/tests
```

The Vite frontend currently has no `dev` script or API proxy. Running Vite
alone causes API requests to receive the Vite HTML page instead of JSON. To
view the integrated app, build the frontend and start the backend:

```powershell
npm --prefix frontend run build
python -m backend.app.launcher
```

For packaging, inspect `backend/idink_tournament.spec` and
`installer/idink_tournament.iss`. Verify the local PyInstaller and Inno Setup
environment and the exact build commands before producing an installer.

## Resume checklist

1. Check `git status --short --branch` and preserve any user changes.
2. Read Milestone 5 in `docs/MILESTONES.md`, SPEC section 11 and its section 14
   scheduler cases, and the Scheduling section of `docs/API.md`.
3. Inspect the existing match, court, tournament, service, router, and test
   patterns before editing.
4. Smoke-test installation, launch, first-run PIN setup, and data preservation
   on uninstall. Do not call it release-ready while Milestones 6 and 7 and the
   release checklist are incomplete.
5. If context is ending, leave a concise checkpoint: completed work, files
   changed, tests run, unresolved items, and the next step.
