"""Tests for the Claude Code and Antigravity packaging adapters."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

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


def test_antigravity_plugin_manifest():
    data = json.loads(
        (ROOT / ".antigravity-plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    assert data["name"] == "geometer"
    assert data["version"] == pyproject_version()
    assert (ROOT / "skills").is_dir()


@pytest.mark.skipif(sys.platform != "win32", reason="installer is PowerShell")
def test_antigravity_installer_merges_without_clobbering(tmp_path):
    config = tmp_path / "space dir" / "mcp_config.json"
    config.parent.mkdir()
    config.write_text(
        json.dumps({"mcpServers": {"other": {"command": "other.exe"}}}),
        encoding="utf-8-sig",
    )
    result = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ROOT / "packaging" / "install_antigravity.ps1"),
            "-RepoPath",
            str(ROOT),
            "-ConfigPath",
            str(config),
            "-CommandPath",
            r"C:\fake path\geometer-mcp.exe",
            "-SkipInstall",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    data = json.loads(config.read_text(encoding="utf-8-sig"))
    assert data["mcpServers"]["other"]["command"] == "other.exe"
    entry = data["mcpServers"]["geometer"]
    assert entry["command"] == r"C:\fake path\geometer-mcp.exe"
    assert entry["env"] == {"GEOMETER_COMPACT": "0"}
    assert (config.parent / "mcp_config.json.bak").exists()


def test_readme_documents_both_hosts():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    for needle in (
        "# Claude Code",
        "/plugin marketplace add JamesonMa/geometer-mcp",
        "/plugin install geometer@geometer-marketplace",
        "# Google Antigravity",
        "install_antigravity.ps1",
        "mcp_config.json",
    ):
        assert needle in text


def test_skill_names_match_their_folders():
    for path in sorted((ROOT / "skills").glob("*/SKILL.md")):
        lines = path.read_text(encoding="utf-8").splitlines()
        assert lines[0] == "---", f"{path} has no frontmatter"
        name = next(
            line.split(":", 1)[1].strip()
            for line in lines[1:]
            if line.startswith("name:")
        )
        assert name == path.parent.name, f"{path}: name {name!r} != folder {path.parent.name!r}"
