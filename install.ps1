param(
    [ValidateSet("client", "server")]
    [string]$Mode = "client",
    [string]$LauncherDir = "",
    [string]$ServerDir = ""
)

$ErrorActionPreference = "Stop"
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  Tekkit 2 v1.2.6 (Path Traced + Distant Horizons + AI Bots)" -ForegroundColor Cyan
Write-Host "  1-Click Installer (Client / Dedicated Server)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { $python = Get-Command py -ErrorAction SilentlyContinue }
if (-not $python) {
    Write-Host "ERROR: Python 3.10+ is required. Install Python from https://www.python.org/downloads/ and re-run." -ForegroundColor Red
    exit 1
}

$script = Join-Path $PSScriptRoot "install.py"
$argsList = @($script)

if ($Mode -eq "server") {
    if (-not $ServerDir) {
        $ServerDir = Read-Host "Enter destination folder for the dedicated server (e.g. C:\MinecraftServers\Tekkit2-PT)"
    }
    $argsList += @("--server", $ServerDir)
} else {
    if (-not $LauncherDir) {
        $candidates = @(
            (Join-Path $env:USERPROFILE "Desktop\MultiMC"),
            (Join-Path $env:APPDATA "PrismLauncher"),
            (Join-Path $env:LOCALAPPDATA "Programs\PrismLauncher"),
            "C:\MultiMC"
        )
        foreach ($c in $candidates) {
            if (Test-Path (Join-Path $c "instances")) {
                $LauncherDir = $c
                break
            }
        }
        if (-not $LauncherDir) {
            $LauncherDir = Read-Host "Enter your MultiMC or Prism Launcher root directory (contains 'instances')"
        } else {
            Write-Host "Detected launcher directory: $LauncherDir" -ForegroundColor Green
        }
    }
    $argsList += @("--launcher-dir", $LauncherDir)
}

& $python.Source @argsList
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "Installation complete!" -ForegroundColor Green
