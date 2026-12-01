# Milestone 1 release process

1. Update the semantic version in `backend/app/__init__.py`, `pyproject.toml`,
   `frontend/package.json`, `installer\idink_tournament.iss`, and this changelog.
2. Add a migration and a fixture from the immediately previous release when the
   database schema changes. Run all backend and frontend tests.
3. On Windows, run `scripts\build.ps1` to build the frontend and PyInstaller
   executable. Compile `installer\idink_tournament.iss` with Inno Setup.
4. On a clean Windows test machine, install the previous release, add a setting,
   install the new release over it, and verify the setting remains intact.
5. Create a GitHub Release in the private repository and hand the installer to
   IDink by shared link or USB.

The v1 installer is unsigned. When Windows SmartScreen prompts, staff should
verify that the installer was provided by IDink, choose **More info**, then
choose **Run anyway**.

## Manual update safety test

1. Build and install version 0.1.0.
2. Create a row in the `setting` table using a test-only key and value.
3. Install version 0.2.0 over the existing installation without uninstalling.
4. Launch the app and confirm the test setting remains in
   `%APPDATA%\IDinkTournament\idink_tournament.db`.
