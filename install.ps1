# ANAMOL FAST FILE SHARE — Windows PowerShell Installer
# Run: irm https://raw.githubusercontent.com/Anamol-yadav7061/anamol-fast-fileshare/main/install.ps1 | iex
param([switch]$InstallPython, [switch]$Minimal)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

Write-Host "============================================================"
Write-Host " ANAMOL FAST FILE SHARE - Windows PowerShell Installer"
Write-Host "============================================================"

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command py -ErrorAction SilentlyContinue }

if (-not $py -and ($InstallPython -or (Get-Command winget -ErrorAction SilentlyContinue))) {
    Write-Host "[*] Installing Python via winget..."
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $py = Get-Command python -ErrorAction SilentlyContinue
}

if (-not $py) {
    Write-Host "[X] Python 3.9+ not found. Run: winget install -e --id Python.Python.3.12"
    exit 1
}

$root = $PSScriptRoot
if (-not $root -or -not (Test-Path (Join-Path $root 'bootstrap.py'))) {
    $base = if ($env:ANAMOL_BASE_URL) { $env:ANAMOL_BASE_URL } else {
        'https://raw.githubusercontent.com/Anamol-yadav7061/anamol-fast-fileshare/main'
    }
    $root = Join-Path $env:TEMP ('anamol-fast-fileshare-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
    $files = @('bootstrap.py', 'pyproject.toml', 'README.md', 'LICENSE',
               'anamol_fileshare/__init__.py', 'anamol_fileshare/__main__.py',
               'anamol_fileshare/cli.py', 'anamol_fileshare/net.py',
               'anamol_fileshare/platform_utils.py', 'anamol_fileshare/server.py',
               'anamol_fileshare/theme.py')
    foreach ($f in $files) {
        $dest = Join-Path $root $f
        New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
        Invoke-WebRequest -Uri "$base/$f" -OutFile $dest -UseBasicParsing
    }
}

$bootstrapArgs = @()
if ($Minimal) { $bootstrapArgs += '--no-path' }
Write-Host "[*] Python: $($py.Source)"
& $py.Source (Join-Path $root 'bootstrap.py') @bootstrapArgs
exit $LASTEXITCODE
