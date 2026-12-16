param(
    [string]$RepoPath = (Split-Path -Parent $PSScriptRoot),
    [string]$ConfigPath = "",
    [string]$CommandPath = "",
    [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"

function Merge-GeometerConfig {
    param(
        [string]$Path,
        [string]$Command
    )

    if (-not [System.IO.Path]::IsPathRooted($Path)) {
        $Path = Join-Path (Get-Location).Path $Path
    }
    $Path = [System.IO.Path]::GetFullPath($Path)

    $parent = Split-Path -Parent $Path
    if (-not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Force -Path $parent | Out-Null
    }

    if (Test-Path -LiteralPath $Path) {
        $backupPath = "$Path.bak"
        if (-not (Test-Path -LiteralPath $backupPath)) {
            Copy-Item -LiteralPath $Path -Destination $backupPath -Force
        }
        $raw = Get-Content -LiteralPath $Path -Raw -Encoding UTF8
        if ([string]::IsNullOrWhiteSpace($raw)) {
            $config = [pscustomobject]@{}
        } else {
            try {
                $config = $raw | ConvertFrom-Json
            } catch {
                throw "Existing MCP config is not valid JSON: $Path"
            }
            if ($null -eq $config -or $config -isnot [System.Management.Automation.PSCustomObject]) {
                throw "Existing MCP config is not a JSON object: $Path"
            }
        }
    } else {
        $config = [pscustomobject]@{}
    }

    if ($null -eq $config.mcpServers) {
        $config | Add-Member -NotePropertyName mcpServers -NotePropertyValue ([pscustomobject]@{}) -Force
    } elseif ($config.mcpServers -isnot [System.Management.Automation.PSCustomObject]) {
        throw "Existing MCP config has a non-object mcpServers value: $Path"
    }

    $entry = [pscustomobject]@{
        command = $Command
        args    = @()
        env     = [pscustomobject]@{ GEOMETER_COMPACT = "0" }
    }
    $config.mcpServers | Add-Member -NotePropertyName geometer -NotePropertyValue $entry -Force

    $json = $config | ConvertTo-Json -Depth 20
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    [IO.File]::WriteAllText($Path, $json + [Environment]::NewLine, $utf8)
}

$RepoPath = (Resolve-Path -LiteralPath $RepoPath).Path
if (-not (Test-Path -LiteralPath (Join-Path $RepoPath "pyproject.toml"))) {
    throw "Geometer source not found at $RepoPath (missing pyproject.toml)."
}

if (-not $SkipInstall -and -not $CommandPath) {
    $uv = Get-Command uv -ErrorAction SilentlyContinue
    if ($uv) {
        & $uv.Source tool install --force $RepoPath
        if ($LASTEXITCODE -ne 0) {
            throw "uv tool install failed."
        }
        $bin = (& $uv.Source tool dir --bin).Trim()
        $CommandPath = Join-Path $bin "geometer-mcp.exe"
    } else {
        $py = Get-Command py -ErrorAction SilentlyContinue
        if (-not $py) {
            throw "Install uv (recommended) or Python 3.11+ with the py launcher, then run this script again."
        }
        $venv = Join-Path $env:LOCALAPPDATA "Geometer\venv"
        if (-not (Test-Path -LiteralPath $venv)) {
            & py -3 -m venv $venv
            if ($LASTEXITCODE -ne 0) {
                throw "Could not create the Geometer virtual environment."
            }
        }
        $python = Join-Path $venv "Scripts\python.exe"
        & $python -m pip install --upgrade --quiet $RepoPath
        if ($LASTEXITCODE -ne 0) {
            throw "pip install failed."
        }
        $CommandPath = Join-Path $venv "Scripts\geometer-mcp.exe"
    }
}

if (-not $CommandPath) {
    throw "No server command resolved. Install uv or Python, or pass -CommandPath."
}
if (Test-Path -LiteralPath $CommandPath -PathType Leaf) {
    $CommandPath = (Resolve-Path -LiteralPath $CommandPath).Path
} elseif (-not $SkipInstall) {
    throw "Installed command not found: $CommandPath"
}

if (-not $ConfigPath) {
    $current = Join-Path $env:USERPROFILE ".gemini\config\mcp_config.json"
    $legacy = Join-Path $env:USERPROFILE ".gemini\antigravity\mcp_config.json"
    if (Test-Path -LiteralPath $current) {
        $ConfigPath = $current
    } elseif (Test-Path -LiteralPath $legacy) {
        $ConfigPath = $legacy
    } else {
        $ConfigPath = $current
    }
}
if (-not [System.IO.Path]::IsPathRooted($ConfigPath)) {
    $ConfigPath = Join-Path (Get-Location).Path $ConfigPath
}
$ConfigPath = [System.IO.Path]::GetFullPath($ConfigPath)

Merge-GeometerConfig -Path $ConfigPath -Command $CommandPath

Write-Host ""
Write-Host "Geometer MCP registered in: $ConfigPath"
Write-Host "  command: $CommandPath"
Write-Host "  backup:  $ConfigPath.bak"
Write-Host ""
Write-Host "Open Antigravity: Settings -> Customizations -> Open MCP Config to confirm."
Write-Host "Then enable the Geometer server if it is listed as disabled."
