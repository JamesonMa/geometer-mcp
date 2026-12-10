"""Tests for the Claude Code and Antigravity packaging adapters."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pyproject_version() -> str:
    for line in (ROOT / "pyproject.toml").read_text(encoding="utf-8").splitlines():
        if line.startswith("version = "):
            return line.split("=", 1)[1].strip().strip('"')
    raise AssertionError("no version in pyproject.toml")


def test_claude_plugin_manifest():
    data = json.loads(
        (ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    assert data["name"] == "geometer"
    assert data["version"] == pyproject_version()
    assert data["license"] == "MIT"
    assert data["mcpServers"]["geometer"]["command"] == "uv"
    assert data["mcpServers"]["geometer"]["args"] == [
        "run",
        "--project",
        "${CLAUDE_PLUGIN_ROOT}",
        "geometer-mcp",
    ]
    assert data["mcpServers"]["geometer"]["env"] == {"GEOMETER_COMPACT": "0"}


def test_claude_marketplace_lists_geometer():
    data = json.loads(
        (ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8")
    )
    assert data["owner"]["name"] == "JamesonMa"
    entry = next(p for p in data["plugins"] if p["name"] == "geometer")
    assert entry["source"] == "./"
    assert entry["version"] == pyproject_version()


def test_claude_project_mcp_starts_the_server():
    data = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))
    server = data["mcpServers"]["geometer"]
    assert server["command"] == "uv"
    assert server["args"] == ["run", "--project", ".", "geometer-mcp"]
