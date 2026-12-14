# Cross-agent installer — design

Date: 2026-12-10
Status: approved by direct instruction ("add support for all normal agents ... directly merge to main")

## Intent

One command makes Geometer available in every mainstream agent on the machine:
Claude Code, Antigravity, opencode, Kimi Code, dsh, Codex, Gemini CLI, Cursor.
The MCP server is installed once; each host gets its config entry and the five
skills.

## Goals

- `python packaging/install_agents.py` from a clone, or
  `geometer-agents` after install.
- Auto-detect installed hosts; `--hosts` selects explicitly.
- Absolute server command; no reliance on PATH.
- Merge, never clobber: other MCP servers survive, every config is backed up.
- Skills copied to each host's skills directory.
- `--dry-run`, `--command`, `--no-install`, `--no-skills` for control and tests.
- Tests cover every adapter, idempotency, BOM handling, dry-run, and detection.

## Non-goals

- No GUI automation; Cursor/Antigravity are configured by file, as documented.
- No project-scope configs; user scope only.
- No new dependencies beyond the standard library.

## Host adapters

| Host | Config | Shape | Skills dir |
|---|---|---|---|
| Claude Code | `claude mcp add -s user` | CLI | `~/.claude/skills` |
| Antigravity | `~/.gemini/config/mcp_config.json` (legacy fallback) | `mcpServers` | `~/.gemini/config/skills` |
| opencode | `~/.config/opencode/opencode.json` | `mcp.<name> = {type:"local", command:[...]}` | `~/.config/opencode/skills` |
| Kimi Code | `~/.kimi-code/mcp.json` | `mcpServers` + `enabled` | `~/.kimi-code/skills` |
| dsh | `~/.dsh/.mcp.json` | `mcpServers` | `~/.claude/skills` (CC roots) |
| Codex | `~/.codex/config.toml` | `[mcp_servers.geometer]` | `~/.codex/skills` |
| Gemini CLI | `~/.gemini/settings.json` | `mcpServers` | `~/.agents/skills` |
| Cursor | `~/.cursor/mcp.json` | `mcpServers` | `~/.cursor/skills` |

`~/.agents/skills` is where Gemini discovers user skills (verified with
`gemini skills list --all`). Kimi accepts `mcpServers` entries with
`enabled: true`. dsh reads Claude Code skill roots and `.mcp.json` documents.

## Approaches considered

1. Per-host PowerShell scripts — rejected: duplicated merge logic, Windows-only.
2. Docs-only snippets — rejected: no skills delivery, eight manual edits.
3. One stdlib Python installer with host adapters (chosen): testable, one
   install of the server, cross-platform.

## Design

- `src/geometer_mcp/agents.py`: host registry, merge functions, CLI `main`.
- `packaging/install_agents.py`: thin wrapper for clone users.
- `pyproject.toml`: console script `geometer-agents`.
- Server resolution: `uv tool install` when uv exists; otherwise a venv under
  the user home with `python -m geometer_mcp` as the command.
- JSON writes are UTF-8 without BOM, read with `utf-8-sig`, previous file copied
  to `.bak`.
- Codex: replace an existing `[mcp_servers.geometer]` table or append one;
  never duplicate.
- Skills: copy each of the five folders; back up a colliding folder to
  `<name>.bak` before overwrite.
- Failures are reported per host and do not abort the rest; exit 1 if any fail.

## Verification

- `tests/test_agent_install.py` with a temporary home: each adapter, preserving
  other servers, BOM input, Codex idempotency, dry-run, detection, skills copy.
- `pytest -q`, `ruff check src tests packaging`, `claude plugin validate .`.
- Dry run against the live home before any real write.

## Left to the builder

- Exact console copy.
- Whether the live machine is configured now or after merge.
