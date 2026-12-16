"""Tests for the cross-agent installer."""

import json
import os
import subprocess
import sys
import tomllib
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


def test_dsh_uses_its_own_skills_root(tmp_path):
    home = _home(tmp_path)
    (home / ".claude").mkdir()
    (home / ".dsh").mkdir()

    results = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["claude", "dsh"], skills=True
    )

    assert all(result.ok for result in results), [r.detail for r in results]
    assert (home / ".claude" / "skills" / "geometer" / "SKILL.md").is_file()
    assert (home / ".dsh" / "skills" / "geometer" / "SKILL.md").is_file()
    assert "skills already installed" not in results[1].detail


def test_duplicate_host_names_copy_skills_once(tmp_path):
    home = _home(tmp_path)
    results = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["cursor", "cursor"], skills=True
    )

    assert all(result.ok for result in results), [r.detail for r in results]
    assert "skills already installed" in results[1].detail


def test_cli_reports_success(tmp_path):
    home = _home(tmp_path)
    exe = tmp_path / "bin" / "geometer-mcp.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"fake")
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
            str(exe),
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
    assert Path(data["mcpServers"]["geometer"]["command"]) == exe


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


def test_legacy_antigravity_config_is_detected_without_gemini(tmp_path):
    home = _home(tmp_path)
    legacy = home / ".gemini" / "antigravity" / "mcp_config.json"
    legacy.parent.mkdir(parents=True)
    legacy.write_text(
        json.dumps({"mcpServers": {"other": {"command": "other.exe"}}}),
        encoding="utf-8",
    )

    results = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=None, skills=False
    )

    assert [result.host for result in results] == ["antigravity"]
    assert results[0].ok, results[0].detail
    data = json.loads(legacy.read_text(encoding="utf-8"))
    assert data["mcpServers"]["geometer"]["command"] == COMMAND
    assert data["mcpServers"]["other"]["command"] == "other.exe"
    assert not (home / ".gemini" / "settings.json").exists()


def test_gemini_marker_is_the_settings_file(tmp_path):
    home = _home(tmp_path)
    (home / ".gemini" / "config").mkdir(parents=True)

    results = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=None, skills=False
    )

    assert [result.host for result in results] == ["antigravity"]


def test_gemini_cli_is_detected_from_settings_file(tmp_path):
    home = _home(tmp_path)
    (home / ".gemini").mkdir(parents=True)
    (home / ".gemini" / "settings.json").write_text("{}", encoding="utf-8")

    results = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=None, skills=False
    )

    assert [result.host for result in results] == ["gemini"]
    assert results[0].ok, results[0].detail


def test_existing_config_backup_is_not_overwritten(tmp_path):
    home = _home(tmp_path)
    path = home / ".cursor" / "mcp.json"
    _seed_json(path)
    original = path.read_text(encoding="utf-8-sig")
    backup = path.with_name("mcp.json.bak")

    for _ in range(2):
        result = agents.install(
            home, ROOT, agents.Server(COMMAND), hosts=["cursor"], skills=False
        )
        assert result[0].ok, result[0].detail
        assert backup.read_text(encoding="utf-8-sig") == original
        assert "geometer" not in backup.read_text(encoding="utf-8-sig")

    agents.uninstall(home, hosts=["cursor"], skills=False)
    assert backup.read_text(encoding="utf-8-sig") == original


def test_reinstall_preserves_user_skill_backup_and_uninstall_restores_it(tmp_path):
    home = _home(tmp_path)
    target = home / ".cursor" / "skills"
    (target / "construct").mkdir(parents=True)
    (target / "construct" / "SKILL.md").write_text("USER CONTENT", encoding="utf-8")
    backup = home / ".cursor" / ".geometer-backups" / "skills" / "construct"

    for _ in range(2):
        result = agents.install(
            home, ROOT, agents.Server(COMMAND), hosts=["cursor"], skills=True
        )
        assert result[0].ok, result[0].detail

    assert (backup / "SKILL.md").read_text(encoding="utf-8") == "USER CONTENT"
    assert (target / "construct" / "SKILL.md").read_text(encoding="utf-8").startswith(
        "---\nname: construct\n"
    )

    results = agents.uninstall(home, hosts=["cursor"], skills=True)
    assert results[0].ok, results[0].detail
    assert "restored from backup" in results[0].detail
    assert (target / "construct" / "SKILL.md").read_text(encoding="utf-8") == "USER CONTENT"
    assert not (target / "geometer").exists()
    assert not backup.exists()


def test_reinstall_without_collision_does_not_create_skill_backup(tmp_path):
    home = _home(tmp_path)
    target = home / ".cursor" / "skills"
    for _ in range(2):
        result = agents.install(
            home, ROOT, agents.Server(COMMAND), hosts=["cursor"], skills=True
        )
        assert result[0].ok, result[0].detail

    backup_root = home / ".cursor" / ".geometer-backups" / "skills"
    assert [path.name for path in backup_root.iterdir()] == [".geometer-managed.json"]

    agents.uninstall(home, hosts=["cursor"], skills=True)
    assert not any(target.iterdir())


def test_codex_handles_annotated_headers_and_env_subtable(tmp_path):
    home = _home(tmp_path)
    path = home / ".codex" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_text(
        'model = "gpt-5"\n\n'
        "[mcp_servers.geometer] # mine\n"
        'command = "old.exe"\n\n'
        "[mcp_servers.geometer.env]\n"
        'FOO = "bar"\n\n'
        "[mcp_servers.other]\n"
        'command = "other.exe"\n',
        encoding="utf-8",
    )
    server = agents.Server(COMMAND, ["-m", "geometer_mcp"])

    result = agents.install(home, ROOT, server, hosts=["codex"], skills=False)
    assert result[0].ok, result[0].detail
    text = path.read_text(encoding="utf-8")
    assert text.count("[mcp_servers.geometer]") == 1
    data = tomllib.loads(text)
    assert data["model"] == "gpt-5"
    assert data["mcp_servers"]["geometer"]["command"] == COMMAND
    assert data["mcp_servers"]["geometer"]["args"] == ["-m", "geometer_mcp"]
    assert "env" not in data["mcp_servers"]["geometer"]
    assert data["mcp_servers"]["other"]["command"] == "other.exe"

    status = agents.report_status(home, hosts=["codex"])[0]
    assert status.ok and "geometer present" in status.detail

    result = agents.install(home, ROOT, server, hosts=["codex"], skills=False)
    assert result[0].ok, result[0].detail
    assert path.read_text(encoding="utf-8").count("[mcp_servers.geometer]") == 1

    result = agents.uninstall(home, hosts=["codex"], skills=False)[0]
    assert result.ok, result.detail
    text = path.read_text(encoding="utf-8")
    assert "mcp_servers.geometer" not in text
    assert tomllib.loads(text)["mcp_servers"] == {"other": {"command": "other.exe"}}
    assert "no geometer entry" in agents.report_status(home, hosts=["codex"])[0].detail


def test_codex_commented_header_is_not_treated_as_entry(tmp_path):
    home = _home(tmp_path)
    path = home / ".codex" / "config.toml"
    path.parent.mkdir(parents=True)
    path.write_text('# [mcp_servers.geometer]\nmodel = "x"\n', encoding="utf-8")

    status = agents.report_status(home, hosts=["codex"])[0]
    assert status.ok and "no geometer entry" in status.detail


def test_non_object_mcp_servers_is_rejected_without_changes(tmp_path):
    home = _home(tmp_path)
    path = home / ".cursor" / "mcp.json"
    path.parent.mkdir(parents=True)
    original = json.dumps({"mcpServers": ["x"], "keep": True})
    path.write_text(original, encoding="utf-8")

    result = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["cursor"], skills=False
    )
    assert not result[0].ok
    assert "mcpServers" in result[0].detail and "JSON object" in result[0].detail
    assert path.read_text(encoding="utf-8") == original
    assert not path.with_name("mcp.json.bak").exists()

    dry = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["cursor"], dry_run=True, skills=False
    )
    assert not dry[0].ok and "JSON object" in dry[0].detail

    status = agents.report_status(home, hosts=["cursor"])[0]
    assert not status.ok and "mcpServers" in status.detail


def test_symlinked_skill_directory_is_replaced_without_crashing(tmp_path):
    home = _home(tmp_path)
    shared = tmp_path / "shared" / "construct"
    shared.mkdir(parents=True)
    (shared / "SKILL.md").write_text("SHARED SKILL", encoding="utf-8")
    target = home / ".cursor" / "skills"
    target.mkdir(parents=True)
    link = target / "construct"
    try:
        os.symlink(shared, link, target_is_directory=True)
    except (OSError, NotImplementedError) as error:
        pytest.skip(f"directory symlinks unavailable: {error}")

    result = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["cursor"], skills=True
    )
    assert result[0].ok, result[0].detail
    assert link.is_dir() and not link.is_symlink()
    assert (link / "SKILL.md").read_text(encoding="utf-8").startswith(
        "---\nname: construct\n"
    )
    assert (shared / "SKILL.md").read_text(encoding="utf-8") == "SHARED SKILL"
    backup = home / ".cursor" / ".geometer-backups" / "skills" / "construct"
    assert (backup / "SKILL.md").read_text(encoding="utf-8") == "SHARED SKILL"


def test_malformed_json_fails_dry_run_status_and_install(tmp_path):
    home = _home(tmp_path)
    path = home / ".cursor" / "mcp.json"
    path.parent.mkdir(parents=True)
    path.write_text("{bad", encoding="utf-8")

    dry = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["cursor"], dry_run=True, skills=False
    )
    assert not dry[0].ok and "invalid JSON" in dry[0].detail

    status = agents.report_status(home, hosts=["cursor"])
    assert not status[0].ok and "invalid" in status[0].detail.lower()

    real = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["cursor"], skills=False
    )
    assert not real[0].ok
    assert path.read_text(encoding="utf-8") == "{bad"


def test_malformed_host_does_not_abort_other_hosts(tmp_path):
    home = _home(tmp_path)
    (home / ".cursor").mkdir()
    (home / ".cursor" / "mcp.json").write_text("{bad", encoding="utf-8")
    (home / ".kimi-code").mkdir()

    results = agents.install(
        home,
        ROOT,
        agents.Server(COMMAND),
        hosts=["cursor", "kimi"],
        skills=False,
    )

    assert [result.ok for result in results] == [False, True]
    assert (home / ".kimi-code" / "mcp.json").is_file()


def test_cli_rejects_missing_command(tmp_path):
    home = _home(tmp_path)
    missing = tmp_path / "missing.exe"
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
            str(missing),
            "--no-install",
            "--no-skills",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 2
    assert "does not exist" in result.stderr
    assert not (home / ".kimi-code" / "mcp.json").exists()


def test_env_root_overrides_are_honored(tmp_path):
    home = _home(tmp_path)
    custom_claude = tmp_path / "custom-claude"
    custom_dsh = tmp_path / "custom-dsh"
    custom_kimi = tmp_path / "custom-kimi"
    env = {
        "CLAUDE_CONFIG_DIR": str(custom_claude),
        "DSH_HOME": str(custom_dsh),
        "KIMI_CODE_HOME": str(custom_kimi),
    }

    hosts = {host.name: host for host in agents.hosts_for(home, env=env)}
    assert hosts["claude"].skills == custom_claude / "skills"
    assert hosts["dsh"].config == custom_dsh / ".mcp.json"
    assert hosts["dsh"].skills == custom_dsh / "skills"
    assert hosts["kimi"].config == custom_kimi / "mcp.json"
    assert hosts["kimi"].skills == custom_kimi / "skills"

    results = agents.install(
        home,
        ROOT,
        agents.Server(COMMAND),
        hosts=["dsh", "kimi", "claude"],
        skills=True,
        env=env,
    )
    assert all(result.ok for result in results), [result.detail for result in results]
    assert (custom_dsh / "skills" / "geometer" / "SKILL.md").is_file()
    assert (custom_kimi / "mcp.json").is_file()
    assert (custom_claude / "skills" / "geometer" / "SKILL.md").is_file()
    assert (home / ".claude.json").is_file()
    assert not (home / ".dsh").exists()


def test_explicit_home_ignores_env_overrides(tmp_path):
    home = _home(tmp_path)
    custom_dsh = tmp_path / "custom-dsh"
    env = dict(os.environ)
    env["DSH_HOME"] = str(custom_dsh)
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "packaging" / "install_agents.py"),
            "--home",
            str(home),
            "--repo",
            str(ROOT),
            "--hosts",
            "dsh",
            "--dry-run",
            "--no-skills",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env=env,
    )
    assert result.returncode == 0, result.stderr
    assert str(home / ".dsh" / ".mcp.json") in result.stdout
    assert str(custom_dsh) not in result.stdout


def test_opencode_jsonc_is_reported_not_silently_ignored(tmp_path):
    home = _home(tmp_path)
    jsonc = home / ".config" / "opencode" / "opencode.jsonc"
    jsonc.parent.mkdir(parents=True)
    original = '{\n  // comment\n  "mcp": {}\n}\n'
    jsonc.write_text(original, encoding="utf-8")

    result = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["opencode"], skills=False
    )
    assert not result[0].ok
    assert "opencode.jsonc" in result[0].detail
    assert jsonc.read_text(encoding="utf-8") == original
    assert not jsonc.with_name("opencode.json").exists()

    dry = agents.install(
        home,
        ROOT,
        agents.Server(COMMAND),
        hosts=["opencode"],
        dry_run=True,
        skills=False,
    )
    assert not dry[0].ok and "opencode.jsonc" in dry[0].detail

    status = agents.report_status(home, hosts=["opencode"])[0]
    assert status.ok and "opencode.jsonc" in status.detail


def test_opencode_json_with_comments_fails_with_clear_error(tmp_path):
    home = _home(tmp_path)
    path = home / ".config" / "opencode" / "opencode.json"
    path.parent.mkdir(parents=True)
    original = '{\n  // comment\n  "mcp": {}\n}\n'
    path.write_text(original, encoding="utf-8")

    result = agents.install(
        home, ROOT, agents.Server(COMMAND), hosts=["opencode"], skills=False
    )
    assert not result[0].ok
    assert "JSONC" in result[0].detail
    assert path.read_text(encoding="utf-8") == original
