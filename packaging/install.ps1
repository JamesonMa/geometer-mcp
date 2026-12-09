param(
    [string]$PluginSource = (Join-Path $PSScriptRoot "plugin"),
    [string]$UserProfileDir = $env:USERPROFILE,
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"

$pluginsRoot = Join-Path $UserProfileDir ".agents\plugins"
$destination = Join-Path $pluginsRoot "geometer"
$marketplacePath = Join-Path $pluginsRoot "marketplace.json"

function Write-JsonFile($path, $object) {
    $json = $object | ConvertTo-Json -Depth 20
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($path, $json, $utf8)
}

function Read-Marketplace {
    if (Test-Path $marketplacePath) {
        $data = Get-Content -Raw $marketplacePath | ConvertFrom-Json
        return $data
    }
    return $null
}

if ($Uninstall) {
    if (Test-Path $destination) {
        Remove-Item -Recurse -Force $destination
    }
    if (Test-Path $marketplacePath) {
        $marketplace = Read-Marketplace
        if ($marketplace) {
            $marketplace | Add-Member -Force -NotePropertyName plugins `
                -NotePropertyValue @($marketplace.plugins | Where-Object { $_ -and $_.name -ne "geometer" })
            Write-JsonFile $marketplacePath $marketplace
        }
    }
    Write-Host ""
    Write-Host "Geometer has been removed." -ForegroundColor Green
    Write-Host "Restart the ChatGPT desktop app to finish."
    exit 0
}

if (-not (Test-Path (Join-Path $PluginSource "plugin.json"))) {
    throw "Geometer is incomplete: plugin.json is missing next to this installer."
}
if (-not (Test-Path (Join-Path $PluginSource "server\geometer-mcp.exe"))) {
    throw "Geometer is incomplete: server\geometer-mcp.exe is missing."
}

New-Item -ItemType Directory -Force -Path $pluginsRoot | Out-Null

if (Test-Path $destination) {
    Remove-Item -Recurse -Force $destination
}
Copy-Item -Path $PluginSource -Destination $destination -Recurse -Force

$marketplace = Read-Marketplace
if (-not $marketplace) {
    $marketplace = [pscustomobject]@{
        name = "personal"
        interface = [pscustomobject]@{ displayName = "Personal Plugins" }
        plugins = @()
    }
}
if (-not ($marketplace.PSObject.Properties.Name -contains "name")) {
    $marketplace | Add-Member -NotePropertyName name -NotePropertyValue "personal"
}
if (-not ($marketplace.PSObject.Properties.Name -contains "interface")) {
    $marketplace | Add-Member -NotePropertyName interface `
        -NotePropertyValue ([pscustomobject]@{ displayName = "Personal Plugins" })
}

$entry = [pscustomobject]@{
    name = "geometer"
    source = [pscustomobject]@{ source = "local"; path = "./geometer" }
    policy = [pscustomobject]@{ installation = "AVAILABLE"; authentication = "ON_INSTALL" }
    category = "Education & Research"
    interface = [pscustomobject]@{ displayName = "Geometer" }
}

$plugins = @($marketplace.plugins | Where-Object { $_ -and $_.name -ne "geometer" })
$plugins += $entry
$marketplace | Add-Member -Force -NotePropertyName plugins -NotePropertyValue $plugins
Write-JsonFile $marketplacePath $marketplace

Write-Host ""
Write-Host "Geometer is installed." -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:"
Write-Host "  1. Close the ChatGPT desktop app completely."
Write-Host "  2. Open it again."
Write-Host "  3. Open Plugins Directory, choose 'Personal Plugins', and install Geometer."
Write-Host "  4. Start a new chat and type @Geometer."
Write-Host ""
Write-Host "If Geometer does not appear, use Settings > Restart or reinstall the app."
Write-Host ""
