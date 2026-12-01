---
applyTo: "backend/app/migrations/**,backend/tests/migrations/**,backend/tests/fixtures/**"
---

# Migration and update safety rules

The core requirement is that data from an older install still works after installing a newer version. Read `docs/SPEC.md` section 4 and the migration notes in `docs/SCHEMA.md` before writing a migration.

- Migrations only add or transform. Never drop or rename a column that holds user data in a single step. Add the new column, copy the data, and remove the old one in a later release if at all.
- SQLite needs Alembic batch mode (`op.batch_alter_table`) for any change to an existing table.
- Every migration bumps `schema_version` in `app_meta`.
- Data migrations must be safe to run on real data: handle NULLs, empty tables, and existing rows. No assumptions that tables are empty.
- Every migration that ships needs a fixture database from the previous release in `backend/tests/fixtures/`, plus an automated test that upgrades each fixture to the latest schema and checks the data is intact.
- Never edit a migration that has already been released. Add a new one.
- Startup order is: check version, back up, migrate, serve. If a migration fails, restore the backup and keep the old data. If the database schema is newer than the app, refuse to start with a clear message.
- Do not put anything user-related in the install folder. The database lives in `%APPDATA%`.
