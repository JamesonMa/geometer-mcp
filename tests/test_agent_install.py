"""Tests for the cross-agent installer."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from geometer_mcp import agents

ROOT = Path(__file__).resolve().parents[1]
COMMAND = "C:/tools/geometer-mcp.exe"


def _home(tmp_path: Path) -> Path:
    home = tmp_path / "home"
    home.mkdir()
    return home


def _seed_json(path: Path, key: str = "mcpServers") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({key: {"other": {"command": "other.exe"}}, "keep": True}),
        encoding="utf-8-sig",
    )


@pytest.mark.parametrize(
    ("host", "config"),
    [
        ("claude", ".claude.json"),
        ("antigravity", ".gemini/config/mcp_config.json"),
        ("kimi", ".kimi-code/mcp.json"),
        ("dsh", ".dsh/.mcp.json"),
        ("gemini", ".gemini/settings.json"),
        ("cursor", ".cursor/mcp.json"),
    ],
)
def test_json_hosts_merge_and_preserve(tmp_path, host, config):
    home = _home(tmp_path)
    path = home / config
    _seed_json(path)

    results = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=[host], skills=False
    )

    assert results[0].ok, results[0].detail
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    assert data["mcpServers"]["other"]["command"] == "other.exe"
    assert data["keep"] is True
    entry = data["mcpServers"]["geometer"]
    assert entry["command"] == COMMAND
    assert entry["args"] == []
    assert (path.parent / (path.name + ".bak")).exists()
    assert not path.read_bytes().startswith(b"\xef\xbb\xbf")


def test_kimi_marks_the_server_enabled(tmp_path):
    home = _home(tmp_path)
    path = home / ".kimi-code" / "mcp.json"
    _seed_json(path)

    agents.install(home, ROOT, agents.Server(COMMAND), hosts=["kimi"], skills=False)

    data = json.loads(path.read_text(encoding="utf-8-sig"))
    assert data["mcpServers"]["geometer"]["enabled"] is True


def test_opencode_uses_a_local_command_list(tmp_path):
    home = _home(tmp_path)
    path = home / ".config" / "opencode" / "opencode.json"
    _seed_json(path, key="mcp")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    data["provider"] = {"x": 1}
    path.write_text(json.dumps(data), encoding="utf-8")

    agents.install(home, ROOT, agents.Server(COMMAND), hosts=["opencode"], skills=False)

    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["provider"] == {"x": 1}
    assert data["mcp"]["other"]["command"] == "other.exe"
    entry = data["mcp"]["geometer"]
    assert entry == {"type": "local", "command": [COMMAND], "enabled": True}


def test_codex_appends_replaces_and_is_idempotent(tmp_path):
    home = _home(tmp_path)
    path = home / ".codex" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_text(
        'model = "gpt-5"\n\n[mcp_servers.other]\ncommand = "other.exe"\n',
        encoding="utf-8",
    )

    server = agents.Server(COMMAND, ["-m", "geometer_mcp"])
    for _ in range(2):
        results = agents.install(home, ROOT, server, hosts=["codex"], skills=False)
        assert results[0].ok, results[0].detail

    text = path.read_text(encoding="utf-8")
    assert text.count("[mcp_servers.geometer]") == 1
    assert 'model = "gpt-5"' in text
    assert "[mcp_servers.other]" in text
    assert f"command = {json.dumps(COMMAND)}" in text
    assert 'args = ["-m", "geometer_mcp"]' in text

    path.write_text(
        text.replace(json.dumps(COMMAND), json.dumps("C:/old/geometer-mcp.exe")),
        encoding="utf-8",
    )
    agents.install(home, ROOT, server, hosts=["codex"], skills=False)
    text = path.read_text(encoding="utf-8")
    assert "C:/old/geometer-mcp.exe" not in text
    assert text.count("[mcp_servers.geometer]") == 1


def test_skills_are_copied_and_collisions_backed_up(tmp_path):
    home = _home(tmp_path)
    target = home / ".cursor" / "skills"
    (target / "construct").mkdir(parents=True)
    (target / "construct" / "SKILL.md").write_text("old skill", encoding="utf-8")

    results = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["cursor"], skills=True
    )

    assert results[0].ok, results[0].detail
    for name in agents.SKILL_NAMES:
        assert (target / name / "SKILL.md").is_file(), name
    assert (target / "construct" / "SKILL.md").read_text(encoding="utf-8").startswith(
        "---\nname: construct\n"
    )
    backup = home / ".cursor" / ".geometer-backups" / "skills" / "construct"
    assert (backup / "SKILL.md").read_text(encoding="utf-8") == "old skill"


def test_dry_run_writes_nothing(tmp_path):
    home = _home(tmp_path)
    path = home / ".kimi-code" / "mcp.json"

    results = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["kimi"], dry_run=True
    )

    assert results[0].ok
    assert not path.exists()
    assert not (home / ".kimi-code" / "skills").exists()


def test_only_detected_hosts_are_configured(tmp_path):
    home = _home(tmp_path)
    (home / ".kimi-code").mkdir()

    results = agents.install(home, ROOT, agents.Server(COMMAND), hosts=None)

    assert [result.host for result in results] == ["kimi"]
    assert (home / ".kimi-code" / "mcp.json").exists()
    assert not (home / ".cursor" / "mcp.json").exists()


def test_shared_skills_root_is_written_once(tmp_path):
    home = _home(tmp_path)
    (home / ".claude").mkdir()
    (home / ".dsh").mkdir()

    results = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["claude", "dsh"], skills=True
    )

    assert all(result.ok for result in results), [r.detail for r in results]
    assert "skills already installed" in results[1].detail
    assert (home / ".claude" / "skills" / "geometer" / "SKILL.md").is_file()


def test_cli_reports_success(tmp_path):
    home = _home(tmp_path)
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "packaging" / "install_agents.py"),
            "--home",
            str(home),
            "--repo",
            str(ROOT),
            "--hosts",
            "kimi",
            "--command",
            COMMAND,
            "--no-install",
            "--no-skills",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "kimi" in result.stdout
    data = json.loads((home / ".kimi-code" / "mcp.json").read_text(encoding="utf-8"))
    assert data["mcpServers"]["geometer"]["command"] == COMMAND


def test_readme_documents_the_cross_agent_installer():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    for needle in (
        "install_agents.py",
        "geometer-agents",
        "opencode",
        "Kimi Code",
        "dsh",
        "Codex",
        "Gemini CLI",
        "Cursor",
    ):
        assert needle in text, needle


def test_cli_dry_run_needs_no_server_install(tmp_path):
    home = _home(tmp_path)
    (home / ".kimi-code").mkdir()
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "packaging" / "install_agents.py"),
            "--home",
            str(home),
            "--repo",
            str(ROOT),
            "--dry-run",
            "--no-skills",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "dry run" in result.stdout
    assert not (home / ".kimi-code" / "mcp.json").exists()


def test_uninstall_removes_only_geometer_and_keeps_other_servers(tmp_path):
    home = _home(tmp_path)
    path = home / ".cursor" / "mcp.json"
    _seed_json(path)
    agents.install(home, ROOT, agents.Server(COMMAND), hosts=["cursor"], skills=False)

    results = agents.uninstall(home, hosts=["cursor"])

    assert results[0].ok, results[0].detail
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    assert "geometer" not in data["mcpServers"]
    assert data["mcpServers"]["other"]["command"] == "other.exe"
    assert data["keep"] is True


def test_uninstall_removes_copied_skills_only(tmp_path):
    home = _home(tmp_path)
    skills_root = home / ".cursor" / "skills"
    (skills_root / "custom").mkdir(parents=True)
    (skills_root / "custom" / "SKILL.md").write_text("mine", encoding="utf-8")
    agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["cursor"], skills=True
    )
    assert (skills_root / "geometer" / "SKILL.md").is_file()

    agents.uninstall(home, hosts=["cursor"], skills=True)

    assert not (skills_root / "geometer").exists()
    assert (skills_root / "custom" / "SKILL.md").read_text(encoding="utf-8") == "mine"


def test_uninstall_codex_removes_its_table_and_keeps_the_rest(tmp_path):
    home = _home(tmp_path)
    path = home / ".codex" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_text('model = "o3"\n\n[mcp_servers.other]\ncommand = "other.exe"\n', encoding="utf-8")
    agents.install(home, ROOT, agents.Server(COMMAND), hosts=["codex"], skills=False)
    assert "[mcp_servers.geometer]" in path.read_text(encoding="utf-8")

    results = agents.uninstall(home, hosts=["codex"], skills=False)

    assert results[0].ok, results[0].detail
    text = path.read_text(encoding="utf-8")
    assert "[mcp_servers.geometer]" not in text
    assert "geometer-mcp.exe" not in text
    assert 'model = "o3"' in text
    assert "[mcp_servers.other]" in text


def test_uninstall_dry_run_changes_nothing(tmp_path):
    home = _home(tmp_path)
    path = home / ".cursor" / "mcp.json"
    _seed_json(path)
    agents.install(home, ROOT, agents.Server(COMMAND), hosts=["cursor"], skills=False)
    before = path.read_text(encoding="utf-8-sig")

    results = agents.uninstall(home, hosts=["cursor"], dry_run=True)

    assert results[0].ok, results[0].detail
    assert path.read_text(encoding="utf-8-sig") == before


def test_cli_uninstall_flag(tmp_path, capsys):
    home = _home(tmp_path)
    path = home / ".cursor" / "mcp.json"
    _seed_json(path)
    agents.install(home, ROOT, agents.Server(COMMAND), hosts=["cursor"], skills=False)

    code = agents.main(
        [
            "--uninstall",
            "--hosts",
            "cursor",
            "--home",
            str(home),
            "--repo",
            str(ROOT),
            "--no-skills",
        ]
    )

    assert code == 0
    assert "cursor" in capsys.readouterr().out
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    assert "geometer" not in data["mcpServers"]


def test_uninstall_does_not_require_a_checkout(tmp_path, capsys):
    home = _home(tmp_path)
    path = home / ".cursor" / "mcp.json"
    _seed_json(path)

    code = agents.main(
        [
            "--uninstall",
            "--hosts",
            "cursor",
            "--home",
            str(home),
            "--repo",
            str(tmp_path / "not-a-checkout"),
            "--no-skills",
        ]
    )

    assert code == 0
    assert "cursor" in capsys.readouterr().out


def test_cli_version_flag(capsys):
    from geometer_mcp import __version__

    with pytest.raises(SystemExit) as exit_info:
        agents.main(["--version"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"geometer-agents {__version__}"


def test_status_reports_install_state_without_writing(tmp_path, capsys):
    home = _home(tmp_path)
    path = home / ".cursor" / "mcp.json"
    _seed_json(path)

    assert agents.main(["--status", "--hosts", "cursor", "--home", str(home)]) == 0
    out = capsys.readouterr().out
    assert "no geometer entry" in out
    assert "skills 0/" in out

    agents.install(home, ROOT, agents.Server(COMMAND), hosts=["cursor"], skills=True)
    before = path.read_text(encoding="utf-8-sig")
    assert agents.main(["--status", "--hosts", "cursor", "--home", str(home)]) == 0
    out = capsys.readouterr().out
    assert "geometer present" in out
    assert "skills 5/5" in out
    assert path.read_text(encoding="utf-8-sig") == before
