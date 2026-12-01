$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

Push-Location $root
try {
    Push-Location (Join-Path $root 'frontend')
    try {
        npm ci
        npm run build
    }
    finally {
        Pop-Location
    }

    Copy-Item (Join-Path $root 'docs\CHANGELOG.md') `
        (Join-Path $root 'backend\app\CHANGELOG.md') -Force
    python -m pip install -e '.[build]'
    python -m PyInstaller --noconfirm --clean `
        (Join-Path $root 'backend\idink_tournament.spec')
}
finally {
    Pop-Location
}
