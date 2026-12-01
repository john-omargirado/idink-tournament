from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

root = Path(SPECPATH).parent
app_root = root / "backend" / "app"

a = Analysis(
    [str(app_root / "launcher.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(app_root / "migrations"), "backend/app/migrations"),
        (str(app_root / "static"), "backend/app/static"),
        (str(app_root / "CHANGELOG.md"), "backend/app"),
    ],
    hiddenimports=(
        collect_submodules("backend.app.migrations.versions")
        + collect_submodules("backend.app.models")
    ),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="IDinkTournament",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)
