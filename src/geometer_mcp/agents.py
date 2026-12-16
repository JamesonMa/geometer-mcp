"""Install the Geometer MCP server into every mainstream agent on this machine.

One server install, one config entry and one skills copy per detected host.
The merge is additive: other MCP servers survive, and every file written is
backed up first. Existing backups are preserved rather than overwritten, and
uninstall restores any skill the installer replaced from its backup.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__

SKILL_NAMES = (
    "construct",
    "drag-test",
    "geometer",
    "get-started",
    "show-figure",
)

_MANAGED_SKILLS_FILE = ".geometer-managed.json"
_CODEX_GEOMETER = ("mcp_servers", "geometer")


@dataclass
class Server:
    command: str
    args: list[str] = field(default_factory=list)


@dataclass
class Host:
    name: str
    config: Path
    kind: str
    skills: Path
    marker: Path
    enabled_key: bool = False
    alt_markers: tuple[Path, ...] = ()


@dataclass
class Result:
    host: str
    ok: bool
    detail: str
    config: str | None = None


def _antigravity_config(home: Path) -> Path:
    current = home / ".gemini" / "config" / "mcp_config.json"
    legacy = home / ".gemini" / "antigravity" / "mcp_config.json"
    if legacy.exists() and not current.exists():
        return legacy
    return current


def _env_root(env: Mapping[str, str] | None, name: str) -> Path | None:
    if not env:
        return None
    value = env.get(name)
    if not value or not value.strip():
        return None
    return Path(value.strip()).expanduser()


def hosts_for(home: Path, env: Mapping[str, str] | None = None) -> list[Host]:
    """Every supported host, with paths resolved under ``home``.

    ``env`` optionally supplies host-specific root overrides (``DSH_HOME``,
    ``KIMI_CODE_HOME``, ``CLAUDE_CONFIG_DIR``); pass nothing for deterministic
    resolution under ``home`` alone.
    """

    claude_root = _env_root(env, "CLAUDE_CONFIG_DIR") or home / ".claude"
    dsh_home = _env_root(env, "DSH_HOME") or home / ".dsh"
    kimi_home = _env_root(env, "KIMI_CODE_HOME") or home / ".kimi-code"

    return [
        Host(
            name="claude",
            config=home / ".claude.json",
            kind="mcpServers",
            skills=claude_root / "skills",
            marker=home / ".claude.json",
            alt_markers=(claude_root,),
        ),
        Host(
            name="antigravity",
            config=_antigravity_config(home),
            kind="mcpServers",
            skills=home / ".gemini" / "config" / "skills",
            marker=home / ".gemini" / "config",
            alt_markers=(
                home / ".gemini" / "antigravity" / "mcp_config.json",
                home / ".gemini" / "antigravity",
            ),
        ),
        Host(
            name="opencode",
            config=home / ".config" / "opencode" / "opencode.json",
            kind="opencode",
            skills=home / ".config" / "opencode" / "skills",
            marker=home / ".config" / "opencode",
        ),
        Host(
            name="kimi",
            config=kimi_home / "mcp.json",
            kind="mcpServers",
            skills=kimi_home / "skills",
            marker=kimi_home,
            enabled_key=True,
        ),
        Host(
            name="dsh",
            config=dsh_home / ".mcp.json",
            kind="mcpServers",
            skills=dsh_home / "skills",
            marker=dsh_home,
        ),
        Host(
            name="codex",
            config=home / ".codex" / "config.toml",
            kind="codex",
            skills=home / ".codex" / "skills",
            marker=home / ".codex",
        ),
        Host(
            name="gemini",
            config=home / ".gemini" / "settings.json",
            kind="mcpServers",
            skills=home / ".agents" / "skills",
            marker=home / ".gemini" / "settings.json",
        ),
        Host(
            name="cursor",
            config=home / ".cursor" / "mcp.json",
            kind="mcpServers",
            skills=home / ".cursor" / "skills",
            marker=home / ".cursor",
        ),
    ]


def _detected(host: Host) -> bool:
    if host.marker.exists():
        return True
    return any(path.exists() for path in host.alt_markers)


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8-sig")
    if not text.strip():
        return {}
    data = json.loads(text)
    if not isinstance(data, dict):
        raise TypeError(f"{path} does not contain a JSON object")
    return data


def _backup(path: Path) -> None:
    backup = path.with_name(path.name + ".bak")
    if path.exists() and not backup.exists():
        shutil.copy2(path, backup)


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _backup(path)
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _entry(host: Host, server: Server) -> dict:
    entry: dict = {"command": server.command, "args": list(server.args)}
    if host.enabled_key:
        entry["enabled"] = True
    return entry


def _servers_key(host: Host) -> str:
    return "mcp" if host.kind == "opencode" else "mcpServers"


def _load_host_json(host: Host) -> tuple[dict, str, dict]:
    try:
        data = _read_json(host.config)
    except json.JSONDecodeError as error:
        hint = ""
        if host.kind == "opencode":
            hint = (
                " (opencode configs may use JSONC comments; this installer only "
                "reads strict JSON)"
            )
        raise ValueError(f"{host.config}: invalid JSON: {error}{hint}") from error
    key = _servers_key(host)
    servers = data.get(key)
    if servers is None:
        servers = {}
    elif not isinstance(servers, dict):
        raise ValueError(
            f"{host.config}: {key!r} must be a JSON object, "
            f"found {type(servers).__name__}"
        )
    return data, key, servers


def _merge_mcp_servers(host: Host, server: Server) -> None:
    data, key, servers = _load_host_json(host)
    servers["geometer"] = _entry(host, server)
    data[key] = servers
    _write_json(host.config, data)


def _opencode_jsonc(host: Host) -> Path:
    return host.config.with_name("opencode.jsonc")


def _ensure_opencode_supported(host: Host) -> None:
    if host.kind != "opencode" or host.config.exists():
        return
    jsonc = _opencode_jsonc(host)
    if jsonc.exists():
        raise ValueError(
            f"{jsonc} exists; this installer edits opencode.json and does not rewrite "
            "JSONC. Add the geometer mcp entry to opencode.jsonc manually."
        )


def _merge_opencode(host: Host, server: Server) -> None:
    _ensure_opencode_supported(host)
    data, key, servers = _load_host_json(host)
    servers["geometer"] = {
        "type": "local",
        "command": [server.command, *server.args],
        "enabled": True,
    }
    data[key] = servers
    _write_json(host.config, data)


def _toml_block(server: Server) -> str:
    command = json.dumps(server.command)
    args = ", ".join(json.dumps(arg) for arg in server.args)
    return f"[mcp_servers.geometer]\ncommand = {command}\nargs = [{args}]\n"


def _codex_table_path(line: str) -> tuple[str, ...] | None:
    match = re.match(r"^\s*\[([^\[\]]+)\]\s*(?:#.*)?$", line.rstrip("\r\n"))
    if not match:
        return None
    parts: list[str] = []
    for raw in match.group(1).split("."):
        part = raw.strip()
        if len(part) >= 2 and part[0] == part[-1] and part[0] in "\"'":
            part = part[1:-1]
        parts.append(part)
    if not parts or any(not part for part in parts):
        return None
    return tuple(parts)


def _is_geometer_table(path: tuple[str, ...]) -> bool:
    return path[:2] == _CODEX_GEOMETER


def _merge_codex(host: Host, server: Server) -> None:
    path = host.config
    path.parent.mkdir(parents=True, exist_ok=True)
    original = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    _backup(path)

    lines = original.splitlines(keepends=True)
    kept: list[str] = []
    insert_at: int | None = None
    index = 0
    while index < len(lines):
        table = _codex_table_path(lines[index])
        if table is not None and _is_geometer_table(table):
            if insert_at is None:
                insert_at = len(kept)
            index += 1
            while index < len(lines) and _codex_table_path(lines[index]) is None:
                index += 1
            continue
        kept.append(lines[index])
        index += 1

    block = _toml_block(server)
    if insert_at is None:
        text = "".join(kept)
        if text and not text.endswith("\n"):
            text += "\n"
        if text.strip():
            text += "\n"
        text += block
    else:
        before = "".join(kept[:insert_at])
        after = "".join(kept[insert_at:])
        if before and not before.endswith("\n"):
            before += "\n"
        text = before + block + after

    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _skills_backup_root(host: Host) -> Path:
    target = host.skills
    return target.parent / ".geometer-backups" / target.name


def _load_managed_skills(backup_root: Path) -> set[str]:
    path = backup_root / _MANAGED_SKILLS_FILE
    if not path.is_file():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, TypeError, ValueError):
        return set()
    installed = data.get("installed") if isinstance(data, dict) else None
    if not isinstance(installed, list):
        return set()
    return {name for name in installed if isinstance(name, str)}


def _save_managed_skills(backup_root: Path, names: set[str]) -> None:
    backup_root.mkdir(parents=True, exist_ok=True)
    (backup_root / _MANAGED_SKILLS_FILE).write_text(
        json.dumps({"installed": sorted(names)}, indent=2) + "\n",
        encoding="utf-8",
    )


def _trees_identical(left: Path, right: Path) -> bool:
    if (
        left.is_symlink()
        or right.is_symlink()
        or not left.is_dir()
        or not right.is_dir()
    ):
        return False
    left_files = sorted(path.relative_to(left) for path in left.rglob("*") if path.is_file())
    right_files = sorted(
        path.relative_to(right) for path in right.rglob("*") if path.is_file()
    )
    if left_files != right_files:
        return False
    return all((left / name).read_bytes() == (right / name).read_bytes() for name in left_files)


def _backup_skill(destination: Path, backup: Path) -> None:
    backup.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink() and not destination.exists():
        backup.mkdir(parents=True, exist_ok=True)
        (backup / ".symlink-target").write_text(
            os.readlink(destination), encoding="utf-8"
        )
    elif destination.is_dir():
        shutil.copytree(destination, backup)
    else:
        shutil.copy2(destination, backup)


def _copy_skills(repo: Path, host: Host, dry_run: bool) -> str:
    source = repo / "skills"
    if not source.is_dir():
        raise FileNotFoundError(f"skills folder not found at {source}")
    target = host.skills
    backup_root = _skills_backup_root(host)
    managed = _load_managed_skills(backup_root)
    backed_up = 0
    copied: set[str] = set()
    for skill in sorted(source.iterdir()):
        if not (skill / "SKILL.md").is_file():
            continue
        destination = target / skill.name
        if dry_run:
            continue
        if destination.exists() or destination.is_symlink():
            ours = skill.name in managed or (
                not destination.is_symlink() and _trees_identical(destination, skill)
            )
            backup = backup_root / skill.name
            if not ours and not (backup.exists() or backup.is_symlink()):
                _backup_skill(destination, backup)
                backed_up += 1
            if destination.is_symlink():
                destination.unlink()
            elif destination.is_dir():
                shutil.rmtree(destination)
            else:
                destination.unlink()
        target.mkdir(parents=True, exist_ok=True)
        shutil.copytree(skill, destination)
        copied.add(skill.name)
    if not dry_run and copied:
        _save_managed_skills(backup_root, managed | copied)
    note = f"; {backed_up} previous skill(s) backed up" if backed_up else ""
    return f"skills -> {target}{note}"


def _resolve_command(command: str) -> str:
    path = Path(command).expanduser()
    if path.is_file():
        return str(path.absolute())
    found = shutil.which(command)
    if found:
        return str(Path(found).absolute())
    raise ValueError(f"--command {command!r} does not exist and was not found on PATH")


def resolve_server(
    repo: Path,
    home: Path,
    command: str | None = None,
    install: bool = True,
) -> Server:
    """Install the server once and return the absolute command to run it."""

    if command:
        return Server(_resolve_command(command))
    if not install:
        raise ValueError("no --command given and installation is disabled")

    uv = shutil.which("uv")
    if uv:
        subprocess.run([uv, "tool", "install", "--force", str(repo)], check=True)
        result = subprocess.run(
            [uv, "tool", "dir", "--bin"],
            check=True,
            capture_output=True,
            text=True,
        )
        binary = Path(result.stdout.strip()) / (
            "geometer-mcp.exe" if os.name == "nt" else "geometer-mcp"
        )
        return Server(str(binary))

    venv = home / ".geometer" / "venv"
    if not venv.exists():
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run(
        [str(python), "-m", "pip", "install", "--upgrade", "--quiet", str(repo)],
        check=True,
    )
    return Server(str(python), ["-m", "geometer_mcp"])


def _select_hosts(
    home: Path,
    hosts: list[str] | None,
    env: Mapping[str, str] | None = None,
) -> list[Host]:
    available = hosts_for(home, env)
    known = {host.name: host for host in available}
    if hosts is None or "all" in hosts:
        return [host for host in available if _detected(host)]
    selected: list[Host] = []
    for name in hosts:
        if name not in known:
            raise ValueError(f"unknown host {name!r}; choose from {sorted(known)}")
        selected.append(known[name])
    return selected


def _remove_json_entry(host: Host, dry_run: bool) -> bool:
    if host.kind == "opencode":
        _ensure_opencode_supported(host)
    if not host.config.exists():
        return False
    data, _key, servers = _load_host_json(host)
    if "geometer" not in servers:
        return False
    if not dry_run:
        del servers["geometer"]
        _write_json(host.config, data)
    return True


def _remove_codex(host: Host, dry_run: bool) -> bool:
    path = host.config
    if not path.exists():
        return False
    lines = path.read_text(encoding="utf-8-sig").splitlines(keepends=True)
    kept: list[str] = []
    found = False
    index = 0
    while index < len(lines):
        table = _codex_table_path(lines[index])
        if table is not None and _is_geometer_table(table):
            found = True
            index += 1
            while index < len(lines) and _codex_table_path(lines[index]) is None:
                index += 1
            continue
        kept.append(lines[index])
        index += 1
    if not found:
        return False
    text = "".join(kept)
    if text and not text.endswith("\n"):
        text += "\n"
    if not dry_run:
        _backup(path)
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    return True


def _restore_skill_backups(host: Host) -> list[str]:
    target = host.skills
    backup_root = _skills_backup_root(host)
    restored: list[str] = []
    if backup_root.is_dir():
        for backup in sorted(backup_root.iterdir()):
            if backup.name.startswith(".") or backup.name not in SKILL_NAMES:
                continue
            destination = target / backup.name
            if destination.exists() or destination.is_symlink():
                continue
            target.mkdir(parents=True, exist_ok=True)
            if backup.is_dir():
                shutil.copytree(backup, destination)
                shutil.rmtree(backup)
            else:
                shutil.copy2(backup, destination)
                backup.unlink()
            restored.append(backup.name)
    manifest = backup_root / _MANAGED_SKILLS_FILE
    if manifest.exists():
        manifest.unlink()
    for root in (backup_root, backup_root.parent):
        try:
            root.rmdir()
        except OSError:
            pass
    return restored


def _remove_skills(host: Host, dry_run: bool) -> tuple[list[str], list[str]]:
    removed: list[str] = []
    for name in SKILL_NAMES:
        destination = host.skills / name
        if (destination / "SKILL.md").is_file():
            removed.append(name)
            if not dry_run:
                if destination.is_symlink():
                    destination.unlink()
                else:
                    shutil.rmtree(destination)
    restored = [] if dry_run else _restore_skill_backups(host)
    return removed, restored


def uninstall(
    home: Path,
    hosts: list[str] | None = None,
    dry_run: bool = False,
    skills: bool = True,
    env: Mapping[str, str] | None = None,
) -> list[Result]:
    """Remove the geometer MCP entry and copied skills from each selected host.

    Other MCP servers and unrelated skills are left untouched. Every changed
    config is backed up to ``.bak`` first (an existing backup is preserved),
    and any skill the installer replaced from a backup is restored.
    """

    selected = _select_hosts(home, hosts, env)
    if not selected:
        return [Result("all", False, "no supported agents detected")]
    results: list[Result] = []
    skill_targets: set[Path] = set()
    for host in selected:
        try:
            if host.kind == "codex":
                removed_entry = _remove_codex(host, dry_run)
            else:
                removed_entry = _remove_json_entry(host, dry_run)
            detail = f"config -> {host.config}"
            if not removed_entry:
                detail += " (no geometer entry)"
            if skills and host.skills not in skill_targets:
                skill_targets.add(host.skills)
                removed, restored = _remove_skills(host, dry_run)
                if removed:
                    detail += (
                        f"; skills removed from {host.skills}: {', '.join(removed)}"
                    )
                else:
                    detail += f"; no skills found at {host.skills}"
                if restored:
                    detail += f"; restored from backup: {', '.join(restored)}"
            results.append(Result(host.name, True, detail, str(host.config)))
        except Exception as error:  # noqa: BLE001 - report per host, keep going
            results.append(Result(host.name, False, str(error)))
    return results


def _validate_existing_config(host: Host) -> None:
    if host.kind == "codex":
        return
    if host.kind == "opencode":
        _ensure_opencode_supported(host)
    _load_host_json(host)


def install(
    home: Path,
    repo: Path,
    server: Server,
    hosts: list[str] | None = None,
    dry_run: bool = False,
    skills: bool = True,
    env: Mapping[str, str] | None = None,
) -> list[Result]:
    """Configure each selected host. ``hosts=None`` means every detected host."""

    selected = _select_hosts(home, hosts, env)
    if not selected:
        return [Result("all", False, "no supported agents detected")]

    results: list[Result] = []
    skill_targets: set[Path] = set()
    for host in selected:
        try:
            if dry_run:
                _validate_existing_config(host)
            else:
                if host.kind == "mcpServers":
                    _merge_mcp_servers(host, server)
                elif host.kind == "opencode":
                    _merge_opencode(host, server)
                elif host.kind == "codex":
                    _merge_codex(host, server)
                else:
                    raise ValueError(f"unknown host kind {host.kind!r}")
            detail = f"config -> {host.config}"
            if skills and host.skills not in skill_targets:
                detail += "; " + _copy_skills(repo, host, dry_run)
                skill_targets.add(host.skills)
            elif skills:
                detail += f"; skills already installed at {host.skills}"
            results.append(Result(host.name, True, detail, str(host.config)))
        except Exception as error:  # noqa: BLE001 - report per host, keep going
            results.append(Result(host.name, False, str(error)))
    return results


def _config_has_geometer(host: Host) -> bool:
    if not host.config.exists():
        return False
    if host.kind == "codex":
        text = host.config.read_text(encoding="utf-8-sig")
        for line in text.splitlines():
            table = _codex_table_path(line)
            if table is not None and _is_geometer_table(table):
                return True
        return False
    _, _, servers = _load_host_json(host)
    return "geometer" in servers


def report_status(
    home: Path,
    hosts: list[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> list[Result]:
    """Read-only report of the geometer config entry and skills per host."""

    selected = _select_hosts(home, hosts, env)
    if not selected:
        return [Result("all", False, "no supported agents detected")]
    results: list[Result] = []
    for host in selected:
        installed_skills = [
            name for name in SKILL_NAMES if (host.skills / name / "SKILL.md").is_file()
        ]
        try:
            configured = _config_has_geometer(host)
        except (OSError, TypeError, ValueError) as error:
            detail = (
                f"config invalid at {host.config}: {error}; skills "
                f"{len(installed_skills)}/{len(SKILL_NAMES)} at {host.skills}"
            )
            results.append(Result(host.name, False, detail, str(host.config)))
            continue
        detail = (
            f"config {'geometer present' if configured else 'no geometer entry'} "
            f"at {host.config}; skills {len(installed_skills)}/{len(SKILL_NAMES)} "
            f"at {host.skills}"
        )
        if (
            host.kind == "opencode"
            and not host.config.exists()
            and _opencode_jsonc(host).exists()
        ):
            detail += f" (note: {_opencode_jsonc(host)} exists; installer only edits opencode.json)"
        results.append(Result(host.name, True, detail, str(host.config)))
    return results


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="geometer-agents",
        description="Install Geometer into every mainstream agent on this machine.",
    )
    parser.add_argument(
        "--home",
        type=Path,
        default=None,
        help=(
            "home directory to configure (default: current user home; an explicit "
            "value ignores DSH_HOME/KIMI_CODE_HOME/CLAUDE_CONFIG_DIR overrides)"
        ),
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Geometer checkout (must contain skills/ and pyproject.toml)",
    )
    parser.add_argument(
        "--hosts",
        default="all",
        help="comma-separated: " + ", ".join(host.name for host in hosts_for(Path.home())),
    )
    parser.add_argument("--command", help="absolute server command; skips installation")
    parser.add_argument("--no-install", action="store_true", help="do not install the server")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-skills", action="store_true")
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="remove the geometer MCP entry and copied skills from each host",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="show whether each host has the geometer entry and skills (read-only)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    explicit_home = args.home is not None
    home = (args.home if explicit_home else Path.home()).expanduser().resolve()
    env = None if explicit_home else os.environ
    repo = args.repo.expanduser().resolve()

    if not (args.uninstall or args.status) and not (repo / "pyproject.toml").is_file():
        print(
            f"error: not a Geometer checkout: {repo} (pass --repo pointing at the clone)",
            file=sys.stderr,
        )
        return 2

    hosts = None if args.hosts.strip() == "all" else [
        name.strip() for name in args.hosts.split(",") if name.strip()
    ]
    if args.uninstall:
        try:
            results = uninstall(
                home,
                hosts=hosts,
                dry_run=args.dry_run,
                skills=not args.no_skills,
                env=env,
            )
        except (TypeError, ValueError) as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
    elif args.status:
        try:
            results = report_status(home, hosts=hosts, env=env)
        except (TypeError, ValueError) as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
    else:
        try:
            if args.dry_run and not args.command:
                server = Server("geometer-mcp")
            else:
                server = resolve_server(
                    repo, home, command=args.command, install=not args.no_install
                )
        except Exception as error:  # noqa: BLE001
            print(f"error: could not prepare the server: {error}", file=sys.stderr)
            return 2
        try:
            results = install(
                home,
                repo,
                server,
                hosts=hosts,
                dry_run=args.dry_run,
                skills=not args.no_skills,
                env=env,
            )
        except (TypeError, ValueError) as error:
            print(f"error: {error}", file=sys.stderr)
            return 2

    failures = 0
    for result in results:
        status = "ok" if result.ok else "FAILED"
        print(f"{result.host:12} {status:6} {result.detail}")
        failures += 0 if result.ok else 1
    if args.dry_run:
        print("dry run: nothing was written")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
