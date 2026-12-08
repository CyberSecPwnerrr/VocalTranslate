$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller pillow
python tools/make_assets.py
python -m PyInstaller --noconfirm VocalTranslate.spec

$iscc = "D:\Inno Setup 7\ISCC.exe"

if (-not (Test-Path $iscc)) {
    throw "Inno Setup 7 was not found."
}

$version = (python -c "from vocaltranslate.version import __version__; print(__version__)").Trim()
& $iscc "/DMyAppVersion=$version" "installer\VocalTranslate.iss"
Write-Host "Installer written to installer\Output"
