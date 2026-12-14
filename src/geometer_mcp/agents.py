"""Install the Geometer MCP server into every mainstream agent on this machine.

One server install, one config entry and one skills copy per detected host.
The merge is additive: other MCP servers survive, and every file written is
backed up first.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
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


def hosts_for(home: Path) -> list[Host]:
    """Every supported host, with paths resolved under ``home``."""

    return [
        Host(
            name="claude",
            config=home / ".claude.json",
            kind="mcpServers",
            skills=home / ".claude" / "skills",
            marker=home / ".claude.json",
        ),
        Host(
            name="antigravity",
            config=_antigravity_config(home),
            kind="mcpServers",
            skills=home / ".gemini" / "config" / "skills",
            marker=home / ".gemini" / "config",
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
            config=home / ".kimi-code" / "mcp.json",
            kind="mcpServers",
            skills=home / ".kimi-code" / "skills",
            marker=home / ".kimi-code",
            enabled_key=True,
        ),
        Host(
            name="dsh",
            config=home / ".dsh" / ".mcp.json",
            kind="mcpServers",
            skills=home / ".claude" / "skills",
            marker=home / ".dsh",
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
            marker=home / ".gemini",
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
    if host.name == "claude":
        return (host.marker.parent / ".claude").is_dir()
    return False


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
    if path.exists():
        shutil.copy2(path, path.with_name(path.name + ".bak"))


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


def _merge_mcp_servers(host: Host, server: Server) -> None:
    data = _read_json(host.config)
    servers = data.get("mcpServers")
    if not isinstance(servers, dict):
        servers = {}
    servers["geometer"] = _entry(host, server)
    data["mcpServers"] = servers
    _write_json(host.config, data)


def _merge_opencode(host: Host, server: Server) -> None:
    data = _read_json(host.config)
    servers = data.get("mcp")
    if not isinstance(servers, dict):
        servers = {}
    servers["geometer"] = {
        "type": "local",
        "command": [server.command, *server.args],
        "enabled": True,
    }
    data["mcp"] = servers
    _write_json(host.config, data)


def _toml_block(server: Server) -> str:
    command = json.dumps(server.command)
    args = ", ".join(json.dumps(arg) for arg in server.args)
    return f"[mcp_servers.geometer]\ncommand = {command}\nargs = [{args}]\n"


def _merge_codex(host: Host, server: Server) -> None:
    path = host.config
    path.parent.mkdir(parents=True, exist_ok=True)
    original = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    _backup(path)

    lines = original.splitlines(keepends=True)
    start = None
    for index, line in enumerate(lines):
        if line.strip() == "[mcp_servers.geometer]":
            start = index
            break

    block = _toml_block(server)
    if start is None:
        text = original
        if text and not text.endswith("\n"):
            text += "\n"
        if text.strip():
            text += "\n"
        text += block
    else:
        end = start + 1
        while end < len(lines) and not lines[end].lstrip().startswith("["):
            end += 1
        text = "".join(lines[:start]) + block + "".join(lines[end:])

    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _copy_skills(repo: Path, host: Host, dry_run: bool) -> str:
    source = repo / "skills"
    if not source.is_dir():
        raise FileNotFoundError(f"skills folder not found at {source}")
    target = host.skills
    backed_up = 0
    for skill in sorted(source.iterdir()):
        if not (skill / "SKILL.md").is_file():
            continue
        destination = target / skill.name
        if dry_run:
            continue
        if destination.exists():
            backup_root = target.parent / ".geometer-backups" / target.name
            backup_root.mkdir(parents=True, exist_ok=True)
            backup = backup_root / skill.name
            if backup.exists():
                shutil.rmtree(backup)
            shutil.copytree(destination, backup)
            shutil.rmtree(destination)
            backed_up += 1
        target.mkdir(parents=True, exist_ok=True)
        shutil.copytree(skill, destination)
    note = f"; {backed_up} previous skill(s) backed up" if backed_up else ""
    return f"skills -> {target}{note}"


def resolve_server(
    repo: Path,
    home: Path,
    command: str | None = None,
    install: bool = True,
) -> Server:
    """Install the server once and return the absolute command to run it."""

    if command:
        return Server(command)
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


def _select_hosts(home: Path, hosts: list[str] | None) -> list[Host]:
    available = hosts_for(home)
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
    if not host.config.exists():
        return False
    data = _read_json(host.config)
    key = "mcp" if host.kind == "opencode" else "mcpServers"
    servers = data.get(key)
    if not isinstance(servers, dict) or "geometer" not in servers:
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
    start = next(
        (i for i, line in enumerate(lines) if line.strip() == "[mcp_servers.geometer]"),
        None,
    )
    if start is None:
        return False
    end = start + 1
    while end < len(lines) and not lines[end].lstrip().startswith("["):
        end += 1
    before = "".join(lines[:start]).rstrip("\n")
    after = "".join(lines[end:]).lstrip("\n")
    text = before + ("\n\n" if before and after else "") + after
    if text and not text.endswith("\n"):
        text += "\n"
    if not dry_run:
        _backup(path)
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    return True


def _remove_skills(host: Host, dry_run: bool) -> list[str]:
    removed: list[str] = []
    for name in SKILL_NAMES:
        destination = host.skills / name
        if (destination / "SKILL.md").is_file():
            removed.append(name)
            if not dry_run:
                shutil.rmtree(destination)
    return removed


def uninstall(
    home: Path,
    hosts: list[str] | None = None,
    dry_run: bool = False,
    skills: bool = True,
) -> list[Result]:
    """Remove the geometer MCP entry and copied skills from each selected host.

    Other MCP servers and unrelated skills are left untouched. Every changed
    config is backed up to ``.bak`` first.
    """

    selected = _select_hosts(home, hosts)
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
                removed = _remove_skills(host, dry_run)
                detail += (
                    f"; skills removed from {host.skills}: {', '.join(removed)}"
                    if removed
                    else f"; no skills found at {host.skills}"
                )
            results.append(Result(host.name, True, detail, str(host.config)))
        except Exception as error:  # noqa: BLE001 - report per host, keep going
            results.append(Result(host.name, False, str(error)))
    return results


def install(
    home: Path,
    repo: Path,
    server: Server,
    hosts: list[str] | None = None,
    dry_run: bool = False,
    skills: bool = True,
) -> list[Result]:
    """Configure each selected host. ``hosts=None`` means every detected host."""

    selected = _select_hosts(home, hosts)
    if not selected:
        return [Result("all", False, "no supported agents detected")]

    results: list[Result] = []
    skill_targets: set[Path] = set()
    for host in selected:
        try:
            if not dry_run:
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
    try:
        if host.kind == "codex":
            text = host.config.read_text(encoding="utf-8-sig")
            return "[mcp_servers.geometer]" in text
        data = _read_json(host.config)
    except (OSError, TypeError, ValueError):
        return False
    key = "mcp" if host.kind == "opencode" else "mcpServers"
    servers = data.get(key)
    return isinstance(servers, dict) and "geometer" in servers


def report_status(home: Path, hosts: list[str] | None = None) -> list[Result]:
    """Read-only report of the geometer config entry and skills per host."""

    selected = _select_hosts(home, hosts)
    if not selected:
        return [Result("all", False, "no supported agents detected")]
    results: list[Result] = []
    for host in selected:
        configured = _config_has_geometer(host)
        installed_skills = [
            name for name in SKILL_NAMES if (host.skills / name / "SKILL.md").is_file()
        ]
        detail = (
            f"config {'geometer present' if configured else 'no geometer entry'} "
            f"at {host.config}; skills {len(installed_skills)}/{len(SKILL_NAMES)} "
            f"at {host.skills}"
        )
        results.append(Result(host.name, True, detail, str(host.config)))
    return results


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="geometer-agents",
        description="Install Geometer into every mainstream agent on this machine.",
    )
    parser.add_argument("--home", type=Path, default=Path.home())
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
    home = args.home.expanduser().resolve()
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
            )
        except (TypeError, ValueError) as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
    elif args.status:
        try:
            results = report_status(home, hosts=hosts)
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
