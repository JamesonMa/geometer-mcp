# Geometer on Claude Code and Antigravity — design

Date: 2026-12-10
Status: awaiting approval

## Intent

The same Geometer engine should install and run in Claude Code and Google
Antigravity, with the five existing skills, without disturbing the ChatGPT
teacher path. Push the result to `JamesonMa/geometer-mcp`.

The server is already host-agnostic: stdio MCP, protocol through
`2025-11-25`. Only packaging and install instructions are missing.

## Goals

- Claude Code: install from GitHub in one command; MCP server and all five
  skills arrive together.
- Antigravity: plugin install carries the skills; one PowerShell installer
  registers the MCP server with absolute paths (Antigravity does not inherit
  Windows PATH).
- Skills: one source of truth at repo-root `skills/`, content unchanged.
- README: a section per host, teacher documentation left intact.
- Tests: manifests, shared skills, and the installer's config merge are
  covered; existing CI stays green.

## Non-goals

- No PyPI publish (install from git for now).
- No bundled executable for these hosts; ChatGPT keeps its Windows bundle.
- No hooks, slash commands, or subagents.
- No Linux/macOS Antigravity installer in this change.

## Constraints (from research)

- Claude Code: `.claude-plugin/plugin.json`, optional
  `.claude-plugin/marketplace.json` at repo root; plugin root holds `skills/`;
  `${CLAUDE_PLUGIN_ROOT}` is the supported variable; `${PLUGIN_ROOT}` is not.
  Project-scope MCP lives in root `.mcp.json` and needs user approval.
- Antigravity: `.antigravity-plugin/plugin.json`; skills at plugin-root
  `skills/<name>/SKILL.md`; MCP config is `mcp_config.json` (global path is
  `~/.gemini/config/mcp_config.json`, older builds use
  `~/.gemini/antigravity/mcp_config.json`); absolute interpreter paths are
  required on Windows.
- Both hosts read the same skill format, so skills are shared verbatim.

## Approaches considered

1. **Developer-only configs** — ship snippets, user installs Python deps and
   edits config. Rejected: two manual steps, no skills delivery.
2. **One-click bundles for both** — extend the PyInstaller installer to both
   hosts. Rejected: Windows-only, duplicates the server, high maintenance.
3. **Hybrid (chosen)** — Claude Code gets a marketplace plugin (server +
   skills in one install); Antigravity gets a plugin for skills plus a small
   installer that registers the server; skills shared from one folder.

## Design

### Layout

```
.claude-plugin/
  plugin.json              # Claude Code plugin: MCP server inline + skills
  marketplace.json         # makes the repo a marketplace
.antigravity-plugin/
  plugin.json              # Antigravity plugin: skills
skills/                    # moved from packaging/plugin/skills/ (unchanged)
  construct/ drag-test/ geometer/ get-started/ show-figure/
.mcp.json                  # project-scope config for people who clone the repo
packaging/
  plugin/plugin.json       # ChatGPT agent-plugins manifest (path unchanged)
  build_plugin.py          # now copies skills/ from the repo root
  install_antigravity.ps1  # new
tests/test_agent_packages.py  # new
```

The repo root is the plugin root for Claude Code and Antigravity. The ChatGPT
bundle is still assembled by `build_plugin.py` and keeps its current shape.

### Claude Code

`.claude-plugin/plugin.json` declares the server inline:

```json
"mcpServers": {
  "geometer": {
    "command": "uv",
    "args": ["run", "--project", "${CLAUDE_PLUGIN_ROOT}", "geometer-mcp"],
    "env": { "GEOMETER_COMPACT": "0" }
  }
}
```

`uv run --project` installs the copied plugin source into its own venv on
first launch. Fallback documented in the README: `pip install -e .` (or
`uv tool install .`) and a user-scope `claude mcp add` with the console
script, for machines without `uv`.

The marketplace entry points at the repo root:

```json
{ "name": "geometer", "source": "./", "version": "0.1.0", ... }
```

Install: `/plugin marketplace add JamesonMa/geometer-mcp`, then
`/plugin install geometer@geometer-marketplace`.

Root `.mcp.json` gives clone users the server without the plugin:

```json
{ "mcpServers": { "geometer": { "command": "uv",
  "args": ["run", "--project", ".", "geometer-mcp"] } } }
```

### Antigravity

`.antigravity-plugin/plugin.json` carries name, version, description; the
loader auto-discovers `skills/`. Install with
`agy plugin install https://github.com/JamesonMa/geometer-mcp`.

`packaging/install_antigravity.ps1`:

1. Locate `uv`; else `py -3` / `python`.
2. With `uv`: `uv tool install --force --from <repo> geometer-mcp`, then read
   the absolute exe path from `uv tool dir --bin`.
   Without `uv`: create `%LOCALAPPDATA%\Geometer\venv` and pip-install the
   repo into it.
3. Merge a `geometer` entry (absolute `command`, no reliance on PATH) into
   `%USERPROFILE%\.gemini\config\mcp_config.json`; also update
   `%USERPROFILE%\.gemini\antigravity\mcp_config.json` when that file already
   exists. Back up before writing; never overwrite other servers.
4. Accept `-ConfigPath` and `-SkipInstall` for tests and dry runs.

README documents the two-step Antigravity flow and the manual JSON for users
who prefer the in-app "Open MCP Config" editor.

### Skills move

`git mv packaging/plugin/skills skills`; `build_plugin.py` copies the folder
into the ChatGPT bundle so that package is unchanged. Skill frontmatter stays
as-is (name + description), valid for both hosts.

### Verification

- `claude plugin validate .claude-plugin` (and `--strict`), plus a launch
  smoke test of the plugin server command.
- Unit tests: manifests parse and carry required fields; all five skills exist
  with frontmatter; installer merge adds `geometer` without clobbering other
  entries (temp config path, `-SkipInstall`).
- `pytest -q`, `ruff check src tests packaging`; `build_plugin.py` packaging
  tests still pass.
- Antigravity GUI cannot be driven here; the config shape follows the
  official docs, and the README says to confirm via Settings → Customizations.

### Push

Work on a branch off `main`, one commit per concern (packaging, Claude,
Antigravity, docs/tests), push to `origin`, open a PR against `main`.

## Left to the builder

- Exact fallback wording when `uv` is absent.
- Whether the Antigravity plugin install is documented before or after the
  installer step.
- Commit granularity.
