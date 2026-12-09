param(
    [string]$UserProfileDir = $env:USERPROFILE
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$root = $PSScriptRoot
$configPath = Join-Path $root "plugin\update.json"
if (-not (Test-Path $configPath)) {
    $configPath = Join-Path $root "update.json"
}
if (-not (Test-Path $configPath)) {
    throw "update.json is missing. Reinstall Geometer from the latest ZIP."
}
$config = Get-Content -Raw $configPath | ConvertFrom-Json
$repo = $config.repo
$assetName = $config.asset

$pluginJson = Join-Path $root "plugin\plugin.json"
$current = (Get-Content -Raw $pluginJson | ConvertFrom-Json).version

Write-Host ""
Write-Host "Geometer $current - checking for updates..." -ForegroundColor Cyan

$headers = @{
    "User-Agent" = "Geometer-Updater"
    "Accept" = "application/vnd.github+json"
}
$release = Invoke-RestMethod -Uri "https://api.github.com/repos/$repo/releases/latest" `
    -Headers $headers -TimeoutSec 20
$latest = ([string]$release.tag_name).TrimStart("v", "V")

function Compare-Version($a, $b) {
    $av = [version]($a.Split("-")[0])
    $bv = [version]($b.Split("-")[0])
    return $av.CompareTo($bv)
}

if ((Compare-Version $latest $current) -le 0) {
    Write-Host "Geometer is up to date (version $current)." -ForegroundColor Green
    exit 0
}

$running = Get-Process -Name "geometer-mcp" -ErrorAction SilentlyContinue
if ($running) {
    Write-Host "Close the ChatGPT desktop app first, then run this again." -ForegroundColor Yellow
    exit 1
}

$asset = $release.assets | Where-Object { $_.name -eq $assetName } | Select-Object -First 1
if (-not $asset) {
    throw "Release $latest does not contain $assetName."
}

$temp = Join-Path $env:TEMP ("Geometer-update-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $temp | Out-Null
$zip = Join-Path $temp $assetName

Write-Host "Downloading Geometer $latest..." -ForegroundColor Cyan
Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $zip -UseBasicParsing -TimeoutSec 300

$unpacked = Join-Path $temp "unpacked"
Expand-Archive -Path $zip -DestinationPath $unpacked -Force
$installer = Join-Path $unpacked "install.ps1"
$newPlugin = Join-Path $unpacked "plugin"
if (-not (Test-Path $installer) -or -not (Test-Path $newPlugin)) {
    throw "The downloaded update is incomplete."
}

Write-Host "Installing Geometer $latest..." -ForegroundColor Cyan
& $installer -PluginSource $newPlugin -UserProfileDir $UserProfileDir

Write-Host ""
Write-Host "Geometer $latest is installed." -ForegroundColor Green
Write-Host "Open the ChatGPT desktop app again to use it."
Write-Host ""
