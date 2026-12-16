# Geometer

[![CI](https://github.com/JamesonMa/geometer-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/JamesonMa/geometer-mcp/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/JamesonMa/geometer-mcp)](https://github.com/JamesonMa/geometer-mcp/releases/latest)

**A geometry tool for ChatGPT, Claude Code and Google Antigravity.** It lets
the assistant build a real figure, measure it, drag its points, and show the
picture — instead of guessing at a theorem.

Repository: **https://github.com/JamesonMa/geometer-mcp**

![A regular pentagon with a point P on arc BC](docs/images/pentagon.png)

ChatGPT normally reasons about geometry in words. This project gives it a
construction graph: points, lines, circles, polygons, conics, measurements and
a drag-test. A conjecture comes back as evidence — “holds on 221/221 valid
samples” — or as a counterexample with a picture. It never claims a proof.

---

# For the teacher

You do **not** need to install Python, run commands, or understand the code.

## If you were sent the Geometer plugin (recommended)

Download the latest ZIP:
**https://github.com/JamesonMa/geometer-mcp/releases/latest**
(asset `Geometer-Plugin-Windows.zip`).

1. Close the ChatGPT desktop app completely.
2. Unzip the folder and double-click **Install Geometer.bat**.
   If Windows shows a warning, click “More info”, then “Run anyway”.
3. When the black window says “Geometer is installed”, press a key to close it.
4. Open the ChatGPT desktop app again.
5. Open **Plugins Directory**, choose **Personal Plugins**, and install
   **Geometer**.
6. Start a new chat and type `@Geometer`, then describe your geometry problem.

Everything is inside the folder; there is no Python to install.

### Updating

Double-click **Update Geometer.bat** (close ChatGPT first). It checks GitHub for
a newer release, downloads it, and installs it. You can also ask ChatGPT:
“Check if Geometer has an update.”

To remove it later, double-click **Uninstall Geometer.bat** and restart the app.

### First thing to try

```text
@Geometer Construct a regular pentagon ABCDE and a point P on arc BC.
Is PA + PD = PB + PC + PE? Drag P and show me the evidence.
```

## If you only have the GitHub link (Codex / Work mode)

You need ChatGPT **Pro** and a chat that can run code: **Codex / Work mode** in
the ChatGPT desktop app. A plain web chat can read the project but cannot run
it.

1. Open **https://github.com/JamesonMa/geometer-mcp**.
2. Start a **new Codex / Work chat** in the ChatGPT desktop app.
3. Copy the message below into the chat.
4. Add your geometry question at the end and send it.

```text
I am a geometry teacher, not a programmer. Please read the README of this
project and set it up for me in your environment:

https://github.com/JamesonMa/geometer-mcp

Use the Python API described in the "For your ChatGPT" section. Do not just
show me code: construct the figure, measure it, and show me the picture. For
any conjecture, use drag_test and tell me how many valid samples held, and show
the counterexample if one exists. Never say "proved" — say "holds on N/N valid
samples".

Then help me with this problem:

<DESCRIBE YOUR GEOMETRY PROBLEM HERE>
```

### Things to try first

- “Construct a regular pentagon ABCDE and a point P on arc BC. Is
  PA + PD = PB + PC + PE? Drag P and show me the evidence.”
- “Build the 10–14–12 triangle with the angle bisector and the perpendicular
  construction. Is ES = 5/3? Are triangles MSE and MAB similar?”
- “Test this theorem from my textbook by dragging. Show me the figure and the
  counterexample if it fails.”

### What you will see

- The constructed figure, drawn as a picture.
- The measurements you asked for.
- A drag-test table: total samples, valid, invalid, holds, fails, and the worst
  sample.
- A PNG of the counterexample when one exists.

If a construction is impossible, the assistant should tell you exactly which
step failed — not invent a nearby result. If it ever says “proved”, ask it to
show the drag-test counts instead.

### If it does not work

- If ChatGPT cannot reach GitHub, upload the project as a ZIP to the chat and
  ask it to work from the extracted folder.
- If setup fails, ask it to run `python -m pytest -q` and show you the error.
- If the chat cannot run code at all, switch to a **Codex / Work** chat or the
  ChatGPT desktop app.

---

# Claude Code

Geometer is a Claude Code plugin: the MCP server and all five skills install
together.

Requirements: Claude Code 2.1+, Python 3.11+, and
[`uv`](https://docs.astral.sh/uv/) (required for the `/plugin install` path;
users without `uv` can use the manual install below instead).

```text
/plugin marketplace add JamesonMa/geometer-mcp
/plugin install geometer@geometer-marketplace
```

The first launch creates a virtual environment inside the plugin and installs
`numpy`, `matplotlib` and `sympy`; it can take a minute. The skills
`get-started`, `construct`, `drag-test`, `show-figure` and `geometer` are
available right away.

If you clone the repository and open it in Claude Code, the root `.mcp.json`
already registers the same server; approve it when prompted.

## Without uv

Install the package into your own Python, then register the console script:

```powershell
git clone https://github.com/JamesonMa/geometer-mcp
cd geometer-mcp
python -m pip install -e .
claude mcp add geometer -- geometer-mcp
```

Copy the skills if you are not using the plugin:

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills" | Out-Null
Copy-Item -Recurse skills\* "$env:USERPROFILE\.claude\skills\"
```

Check the server with `claude mcp list`; validate the manifests with
`claude plugin validate .`.

---

# Google Antigravity

Two steps: the plugin supplies the skills, the installer registers the MCP
server.

```powershell
git clone https://github.com/JamesonMa/geometer-mcp
cd geometer-mcp
agy plugin install https://github.com/JamesonMa/geometer-mcp
powershell -ExecutionPolicy Bypass -File packaging\install_antigravity.ps1
```

The installer uses `uv tool install` when `uv` is available, otherwise a local
virtual environment under `%LOCALAPPDATA%\Geometer`. It writes an absolute
command path into `%USERPROFILE%\.gemini\config\mcp_config.json` (falling back
to the older `.gemini\antigravity\mcp_config.json` when that file exists),
backs up the previous file to `mcp_config.json.bak` (an existing backup is
preserved), and leaves every other server untouched. Antigravity does not
inherit the Windows `PATH`, which is why the path must be absolute.

Confirm the server in Antigravity under **Settings → Customizations → Open MCP
Config** (older builds: the agent panel's `...` menu → MCP Servers → Manage MCP
Servers). If you prefer to edit that file yourself, add:

```json
{
  "mcpServers": {
    "geometer": {
      "command": "C:\\path\\to\\geometer-mcp.exe",
      "args": [],
      "env": { "GEOMETER_COMPACT": "0" }
    }
  }
}
```

---

# Every other agent

One installer detects the agents on the machine, installs the server once, and
writes each agent's MCP entry and skills:

```powershell
python -m pip install -e .
python packaging\install_agents.py --dry-run   # show what would change
python packaging\install_agents.py             # configure every detected agent
```

On macOS/Linux use `python packaging/install_agents.py`. After installing the
package, `geometer-agents` is the same command.

| Agent | Config written | Skills copied to |
|---|---|---|
| Claude Code | `~/.claude.json` (`mcpServers`) | `~/.claude/skills` |
| Antigravity | `~/.gemini/config/mcp_config.json` | `~/.gemini/config/skills` |
| opencode | `~/.config/opencode/opencode.json` (`mcp`) | `~/.config/opencode/skills` |
| Kimi Code | `~/.kimi-code/mcp.json` | `~/.kimi-code/skills` |
| dsh | `~/.dsh/.mcp.json` | `~/.dsh/skills` |
| Codex | `~/.codex/config.toml` (`[mcp_servers.geometer]`) | `~/.codex/skills` |
| Gemini CLI | `~/.gemini/settings.json` | `~/.agents/skills` |
| Cursor | `~/.cursor/mcp.json` | `~/.cursor/skills` |

Every config is backed up to `<file>.bak` before its first change (an existing
`.bak` is preserved), and other MCP servers are preserved. A user skill that
collides with one of the five Geometer skills is moved to
`<skills-parent>/.geometer-backups/<skills-dir>/<skill>` and restored by
`--uninstall`. When `--home` is not given, `DSH_HOME`, `KIMI_CODE_HOME` and
`CLAUDE_CONFIG_DIR` override those hosts' default directories. Useful flags:
`--hosts kimi,opencode` to choose, `--command` to point at an existing server
binary, `--no-install` to skip the install, `--no-skills` to write only MCP
entries. To remove the geometer entries and the five copied skill folders
again, run `geometer-agents --uninstall` (add `--dry-run` to preview); other
servers and skills stay untouched. Run `geometer-agents --status` to see,
read-only, which hosts have the entry and how many skills are installed.
The installer edits `opencode.json` only; a home whose config is only
`opencode.jsonc` is reported rather than modified.

If your client is not listed, any MCP client accepts the same stdio server:

```json
{
  "mcpServers": {
    "geometer": {
      "command": "C:\\path\\to\\geometer-mcp.exe",
      "args": []
    }
  }
}
```

Copy the five folders under `skills/` into that client's skills directory if it
supports `SKILL.md` skills.

---

# For your ChatGPT

You are the assistant setting this up for a geometry teacher. Read this whole
section before acting. Your job is to **run the library and show geometry**, not
to print code and stop.

If the Geometer plugin is already installed, the MCP tools and the bundled
skills are available: read `get-started`, then `drag-test`, `construct` and
`show-figure`. Use the tools directly. The rest of this section is the same
engine through the Python API, for the GitHub/Codex path.

## Setup

```bash
git clone https://github.com/JamesonMa/geometer-mcp
cd geometer-mcp
python -m pip install -e ".[dev]"
python -m pytest -q          # all tests must pass
```

If installation is not possible, run from the source tree:

```bash
PYTHONPATH=src python your_script.py
# Windows PowerShell: $env:PYTHONPATH="src"
```

Python 3.11–3.13. Dependencies: `numpy`, `matplotlib`, `sympy`. Rendering uses
the matplotlib Agg backend and needs no display.

If your environment supports MCP stdio servers, an alternative is
`python -m geometer_mcp`, then call the `catalog` tool. Otherwise use the Python
API below; it exposes the same engine.

## The API in one screen

```python
from geometer_mcp.core import Figure

f = Figure()
a = f.call("pt_free", {"x": 0.0, "y": 0.0})
b = f.call("pt_free", {"x": 3.0, "y": 4.0})
f.set_label(a.id, "A")
f.set_label(b.id, "B")

print(f.call("ms_distance", {"a": "A", "b": "B"}).state)
# {'value': 5.0, 'kind': 'number'}
```

- `Figure.call(op, args)` runs one operation and returns the created object:
  `.id`, `.kind`, `.label`, `.state`.
- References are ids (`p0`, `l1`) or labels (`A`, `P`). Labels must be unique.
- Operations are grouped by family: `pt_` points, `ln_` lines and segments,
  `ci_` circles and arcs, `pg_` polygons, `cn_` conics, `lo_` loci, `tf_`
  transforms, `ms_` measurements, `pr_` predicates, `cl_` classical
  constructions, `mc_` macros. The full list is in `docs/catalog.md`, or call
  the `catalog` tool.
- Meta tools: `catalog`, `batch`, `check_relation`, `exact_check`, `drag_test`,
  `drag_test_many`, `snapshot`, `check_for_updates`.
- Relations are strings in a small safe language. A distance is `dist(P, A)`,
  never `PA`.

```python
from geometer_mcp.rel import check_relation
check_relation(f, "dist(A, B) == 5")
# {'expression': ..., 'holds': True, 'residual': 0.0,
#  'margin': -0.0, 'tolerance': 1e-09}
```

## Drag-testing a conjecture

```python
from geometer_mcp.drag import drag_test
from geometer_mcp.fixtures import build_pentagon

figure = build_pentagon()          # regular pentagon; P is restricted to arc BC
report = drag_test(
    figure,
    "dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)",
    n=200,
    seed=0,
)

print(report.total, report.valid, report.invalid, report.holds, report.fails)
# 221 221 0 221 0
```

Dragging `P` over the whole circle instead:

```python
figure = build_pentagon()
figure.call("fig_range", {"ref": figure.resolve("P"), "lo": 0.0, "hi": 360.0})
report = drag_test(
    figure,
    "dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)",
    n=200,
    seed=0,
)
# total 221, valid 221, invalid 0, holds 54, fails 167, max_residual ≈ 4.27
```

![The worst valid sample when P leaves arc BC](docs/images/pentagon-counterexample.png)

`report.worst` is the valid sample with the largest residual, and `report.png`
is a PNG of it. Save it and show the teacher:

```python
from pathlib import Path
Path("counterexample.png").write_bytes(report.png)
```

Other report fields: `max_residual`, `min_margin`, `seed`, `valid_fraction`,
`inconclusive`, `tolerance`.

## Exact checks

```python
from geometer_mcp.exact import exact_check
from geometer_mcp.fixtures import build_triangle_10_14_12

figure = build_triangle_10_14_12()
print(exact_check(figure, "dist(E, S) == 5/3"))
# {'holds': True, 'status': 'verified', 'detail': ...}
print(exact_check(figure, "similar(M, S, E, M, A, B)"))
# {'holds': True, 'status': 'verified', 'detail': ...}
```

Status is `verified`, `unavailable` (coordinates are not representable, or
sympy cannot decide) or `failed`. `holds` may be `None` for `unavailable`.

## Pictures

```python
from geometer_mcp.render import render_snapshot

png, svg, summary = render_snapshot(
    figure,
    labels=True,
    measurements=["dist(E, S)"],
    size=(900, 600),
)
# png: bytes — save as .png and show it
# svg: text — save as .svg for a vector copy
# summary: markdown list of every object and its coordinates
```

![The 10-14-12 triangle](docs/images/triangle-10-14-12.png)

## Rules you must follow

1. **Construct, measure, show.** Do not answer a geometry question with a
   formula alone when the figure can be built. Build it, measure it, show it.
2. **Never say “proved.”** For a conjecture, use `drag_test` and report total /
   valid / invalid / holds / fails, the seed, and the worst sample. Say
   “holds on N/N valid samples within tolerance” or show the counterexample.
3. **Invalid is not a failure.** A construction that cannot be completed is
   excluded from the denominator. If the valid fraction is below 50%, say the
   result is **inconclusive**.
4. **Exact mode is not a proof over free parameters.** It checks the current
   configuration only. Report `unavailable` honestly.
5. **Do not silently change the figure.** State any assumption you added and
   keep labels stable so the teacher can follow.
6. **Report structured errors.** If an operation raises `DegenerateError`,
   `NoIntersectionError`, `UnknownObjectError`, etc., say which step failed and
   why. Do not substitute a nearby result.
7. **Branch indices are ordered by (x, y), not followed continuously.** If two
   intersections cross under a drag, their branch numbers can swap. This is
   documented, not a bug.
8. **Conics and loci are sampled.** Their intersections are numerically refined.
   Use `exact_check` only where the coordinates are exact.
9. **Updates.** If the teacher asks whether Geometer is up to date, call
   `check_for_updates`. If `update_available` is true, tell him to close
   ChatGPT, double-click **Update Geometer.bat**, then reopen ChatGPT. Never
   update the files while the app is running.

## What it cannot do

- No automated theorem prover and no symbolic proof over free parameters.
- No 3D.
- Conics and loci are sampled polylines; intersections are numerical.
- The relation language has no bound variables; graph and parametric curves
  take polynomial coefficient arrays.

## Safety

- The core geometry library makes no network calls and collects no telemetry.
  The optional `check_for_updates` tool and **Update Geometer.bat** contact
  GitHub Releases only when explicitly used.
- `fig_load` and `fig_save` read and write a path you give them on the machine
  running the code. Use them only when the teacher asks for a saved figure, and
  only with paths he chooses.
- Relation strings never reach `eval` or `exec`.

## License

MIT. See [LICENSE](LICENSE).
