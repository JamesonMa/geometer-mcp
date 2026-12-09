"""Tests for the ChatGPT desktop plugin package and its installer."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "packaging"
PLUGIN = PACK / "plugin"


def pyproject_version() -> str:
    for line in (ROOT / "pyproject.toml").read_text(encoding="utf-8").splitlines():
        if line.startswith("version = "):
            return line.split("=", 1)[1].strip().strip('"')
    raise AssertionError("no version in pyproject.toml")


def test_the_plugin_manifest_is_complete():
    manifest = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "geometer"
    assert manifest["version"] == pyproject_version()
    assert manifest["license"] == "MIT"
    interface = manifest["extensions"]["com.openai"]["interface"]
    assert interface["displayName"] == "Geometer"
    assert interface["category"] == "Education & Research"
    assert interface["composerIcon"] == "./assets/icon.png"
    assert (
        manifest["extensions"]["com.openai"]["onboardingSkill"]
        == "./skills/get-started/SKILL.md"
    )


def test_the_codex_compatibility_manifest_points_at_skills_and_mcp():
    manifest = json.loads(
        (PLUGIN / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    assert manifest["name"] == "geometer"
    assert manifest["skills"] == "./skills/"
    assert manifest["mcpServers"] == "./mcp.json"
    assert manifest["interface"]["category"] == "Education & Research"


def test_every_skill_has_frontmatter_and_content():
    skills = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
    assert len(skills) >= 4
    for path in skills:
        text = path.read_text(encoding="utf-8")
        assert text.startswith("---\n"), f"{path} has no frontmatter"
        assert "\nname:" in text and "\ndescription:" in text
        assert len(text) > 300
    core = (PLUGIN / "skills" / "geometer" / "SKILL.md").read_text(encoding="utf-8")
    assert "drag_test" in core
    assert "catalog" in core
    drag = (PLUGIN / "skills" / "drag-test" / "SKILL.md").read_text(encoding="utf-8")
    assert "Never say" in drag and "proved" in drag


def test_the_mcp_config_launches_the_bundled_server():
    config = json.loads((PLUGIN / "mcp.json").read_text(encoding="utf-8"))
    server = config["mcpServers"]["geometer"]
    assert server["type"] == "stdio"
    assert server["command"] == "${PLUGIN_ROOT}/server/geometer-mcp.exe"
    assert server["cwd"] == "${PLUGIN_ROOT}"


def test_the_icon_and_logo_exist():
    for name in ("icon.png", "logo.png"):
        data = (PLUGIN / "assets" / name).read_bytes()
        assert data.startswith(b"\x89PNG\r\n\x1a\n")


def test_the_teacher_readme_exists():
    text = (PACK / "README-FIRST.txt").read_text(encoding="utf-8")
    assert "Install Geometer" in text
    assert "Update Geometer" in text
    assert "restart" in text.lower()
    assert "Python" in text and "NOT" in text


def test_the_update_files_are_packageable():
    config = json.loads((PLUGIN / "update.json").read_text(encoding="utf-8"))
    assert config["repo"] == "JamesonMa/geometer-mcp"
    assert config["asset"] == "Geometer-Plugin-Windows.zip"
    assert (PACK / "update.ps1").exists()
    assert (PACK / "Update Geometer.bat").exists()
    script = (PACK / "update.ps1").read_text(encoding="utf-8")
    assert "releases/latest" in script
    assert "Expand-Archive" in script
    assert "install.ps1" in script


@pytest.mark.skipif(sys.platform != "win32", reason="the installer is PowerShell")
def test_the_installer_installs_merges_and_uninstalls(tmp_path):
    source = tmp_path / "source"
    shutil.copytree(PLUGIN, source)
    (source / "server").mkdir()
    (source / "server" / "geometer-mcp.exe").write_bytes(b"fake exe")

    home = tmp_path / "home"
    marketplace = home / ".agents" / "plugins" / "marketplace.json"
    marketplace.parent.mkdir(parents=True)
    marketplace.write_text(
        json.dumps(
            {
                "name": "personal",
                "interface": {"displayName": "Personal Plugins"},
                "plugins": [
                    {
                        "name": "other",
                        "source": {"source": "local", "path": "./other"},
                        "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                        "category": "Productivity",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    def run_installer(*extra):
        return subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(PACK / "install.ps1"),
                "-PluginSource",
                str(source),
                "-UserProfileDir",
                str(home),
                *extra,
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

    result = run_installer()
    assert result.returncode == 0, result.stderr

    installed = home / ".agents" / "plugins" / "geometer"
    assert (installed / "plugin.json").exists()
    assert (installed / "server" / "geometer-mcp.exe").exists()

    data = json.loads(marketplace.read_text(encoding="utf-8-sig"))
    names = [entry["name"] for entry in data["plugins"]]
    assert names.count("geometer") == 1
    assert "other" in names
    entry = next(item for item in data["plugins"] if item["name"] == "geometer")
    assert entry["source"]["path"] == "./geometer"
    assert entry["policy"]["installation"] == "AVAILABLE"

    # installing again must not duplicate the entry
    assert run_installer().returncode == 0
    data = json.loads(marketplace.read_text(encoding="utf-8-sig"))
    assert [item["name"] for item in data["plugins"]].count("geometer") == 1

    assert run_installer("-Uninstall").returncode == 0
    assert not installed.exists()
    data = json.loads(marketplace.read_text(encoding="utf-8-sig"))
    assert [item["name"] for item in data["plugins"]] == ["other"]
