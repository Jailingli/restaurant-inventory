$ErrorActionPreference = "Stop"

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$buildVenv = Join-Path $env:TEMP "restaurant-inventory-windows-build-venv"
$distDir = Join-Path $PSScriptRoot "dist"
$workDir = Join-Path $env:TEMP "restaurant-inventory-pyinstaller"
$frontendDir = Join-Path $projectRoot "frontend"
$backendDir = Join-Path $projectRoot "backend"

Push-Location $projectRoot
try {
    $pythonBase = $null
    $pythonPrefixArgs = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $pythonBase = "py"
        $pythonPrefixArgs = @("-3.12")
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        $pythonBase = (Get-Command python).Source
        $pythonPrefixArgs = @()
    } else {
        throw "Python 3.12 x64 is required. Install Python and make sure py or python is on PATH."
    }
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
        throw "Node.js 22 x64 is required to build the frontend."
    }

    $pythonVersion = (& $pythonBase @pythonPrefixArgs -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')").Trim()
    if ($LASTEXITCODE -ne 0 -or $pythonVersion -ne "3.12") {
        throw "Python 3.12 x64 is required to build the Windows installer."
    }
    $pythonBits = (& $pythonBase @pythonPrefixArgs -c "import struct; print(struct.calcsize('P') * 8)").Trim()
    if ($LASTEXITCODE -ne 0 -or $pythonBits -ne "64") {
        throw "Python 3.12 x64 is required to build the Windows installer."
    }

    if (-not (Test-Path (Join-Path $buildVenv "Scripts\python.exe"))) {
        & $pythonBase @pythonPrefixArgs -m venv $buildVenv
        if ($LASTEXITCODE -ne 0) { throw "Unable to create the Windows build environment." }
    }
    $python = Join-Path $buildVenv "Scripts\python.exe"
    & $python -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "Unable to install Python build dependencies." }
    & $python -m pip install -r (Join-Path $backendDir "requirements.txt") pyinstaller==6.15.0
    if ($LASTEXITCODE -ne 0) { throw "Unable to install application dependencies." }

    npm ci --prefix $frontendDir
    if ($LASTEXITCODE -ne 0) { throw "Unable to install frontend dependencies." }
    npm run build --prefix $frontendDir
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed." }

    New-Item -ItemType Directory -Force -Path $distDir | Out-Null
    & $python -m PyInstaller `
        --noconfirm `
        --clean `
        --onedir `
        --windowed `
        --name RestaurantInventoryServer `
        --paths $backendDir `
        --distpath $distDir `
        --workpath $workDir `
        --specpath $workDir `
        --add-data "$(Join-Path $frontendDir 'dist');app/static" `
        --collect-all uvicorn `
        --collect-all passlib `
        --collect-all bcrypt `
        --collect-submodules sqlalchemy `
        --hidden-import app.main `
        --hidden-import seed `
        --hidden-import sqlalchemy.dialects.sqlite `
        (Join-Path $backendDir "start_windows.py")
    if ($LASTEXITCODE -ne 0) { throw "Windows application packaging failed." }

    $isccPath = (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source
    if (-not $isccPath) {
        $defaultIscc = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
        if (Test-Path $defaultIscc) { $isccPath = $defaultIscc }
    }
    if (-not $isccPath) {
        throw "Install Inno Setup 6, then rerun this script to create the setup.exe."
    }
    & $isccPath (Join-Path $PSScriptRoot "installer.iss")
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup installer compilation failed." }

    Write-Host "Installer created in $(Join-Path $PSScriptRoot 'output')"
} finally {
    Pop-Location
}
