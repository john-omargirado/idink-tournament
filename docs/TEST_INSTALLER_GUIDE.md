# Test build and installer guide

This is a test build, not a release. Milestone 4 division match, standings,
bracket, scoring, draw, and audit screens and the Milestone 5 court board are
available. Milestones 6 and 7 remain incomplete.

## Current build status

The PyInstaller application bundle is `dist/IDinkTournament.exe`. The
per-user Inno Setup installer is
`dist/installer/IDinkTournament-Setup-0.1.0.exe`. The installer targets the
current user's `%LOCALAPPDATA%\Programs\IDinkTournament` folder and does not
require administrator privileges.

The app executable has not been runtime-smoke-tested. The launcher binds to
all network interfaces; do not run this test build on a shared or untrusted
network until the later LAN-access controls are implemented and tested.

If an earlier install opens a blank page, its backend may not be serving the
built JavaScript and CSS assets. Build and install the latest version using the
commands below. This does not require deleting `%APPDATA%\IDinkTournament`;
that folder contains tournament data.

## Build the installer

From the repository root, build the frontend and backend bundle:

```powershell
npm --prefix frontend run build
python -m PyInstaller --noconfirm --clean backend/idink_tournament.spec
```

Install Inno Setup 6 for the current user, then compile the installer:

```powershell
& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" "installer\idink_tournament.iss"
```

The installer is written to
`dist/installer/IDinkTournament-Setup-0.1.0.exe`.

## Try the installed application

Only test on a controlled machine/network:

1. Run `dist/installer/IDinkTournament-Setup-0.1.0.exe` and keep the
   per-user installation folder.
2. Launch IDink Tournament Manager from the Start menu.
3. On first launch, set an organizer PIN and save the one-time recovery code.
4. Create a tournament, a `pools_knockout` division, and pairs.
5. Open the division, run and lock the draw, then enter match scores. Try the
   score-edit preview and audit screen.
6. Open the court board and verify assignment and match start.
7. Uninstall the app and confirm `%APPDATA%\IDinkTournament` is still present.

Tournament data is stored in `%APPDATA%\IDinkTournament`, outside the install
folder. Do not delete that directory when removing a test build. Closing the
browser does not stop the background server; end `IDinkTournament.exe` from
Task Manager when finished testing.
