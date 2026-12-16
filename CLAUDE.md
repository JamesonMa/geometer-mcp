# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

Geometer is a headless dynamic-geometry scratchpad exposed as an MCP server, with a Python API for the same engine. It lets an assistant build a construction graph (points, lines, circles, polygons, conics, loci, transforms, measurements, predicates, classical constructions, macros), drag-test conjectures numerically, check relations exactly at the current configuration, and render figures to PNG/SVG. It ships as a Claude Code plugin, a Google Antigravity plugin, a Windows ChatGPT desktop plugin bundle, and via a cross-agent installer.

Layout: `src/geometer_mcp/` (engine, MCP server, CLI), `tests/`, `skills/` (five agent skills), `packaging/` (plugins, installers, PyInstaller build), `docs/` (design specs under `docs/superpowers/`, generated `docs/catalog.md`), `examples/`.

## Commands

```bash
pip install -e ".[dev]"           # or: uv sync --extra dev / uv run --extra dev ...
pytest -q                         # full suite; pythonpath=src, -p no:anyio are set in pyproject
pytest tests/test_drag.py::test_name -q   # single test
ruff check src tests packaging    # CI lint (line-length 100)
geometer-mcp                      # run the MCP stdio server (also: python -m geometer_mcp)
geometer-mcp --compact            # same as GEOMETER_COMPACT=1 (core families only)
geometer-mcp --version | --help
python packaging/install_agents.py --dry-run   # cross-agent installer preview (or: geometer-agents)
python packaging/build_plugin.py  # build Windows ChatGPT plugin zip (PyInstaller, Windows only)
python -m pytest tests/test_plugin_package.py tests/test_packaged_server.py -q
claude plugin validate .          # validate plugin manifests
```

CI (`.github/workflows/ci.yml`) runs `ruff check src tests packaging` and `pytest -q` on Ubuntu and Windows, Python 3.11–3.13. The plugin workflow builds on `v*` tags and requires those two packaging tests to pass.

## Architecture

### Figure = operation DAG (`core.py`, `registry.py`)

- `Figure` holds `objs: dict[id, Obj]` where `Obj` stores `id`, `kind`, `op`, `label`, `params`, `state`. `params` are the construction recipe (refs stored as resolved ids); `state` is the cached numeric result.
- `Figure.call(op_name, args)` looks up the `OpSpec` in the global `REGISTRY`, merges defaults, resolves `ref`/`pointlist` args (accepting id or unique label), creates the object (kind = `spec.returns`, or the source object's kind for transforms), snapshots for undo, and recomputes the whole graph in topological order. A failed computation rolls back the object and snapshot.
- `action=True` ops mutate the figure instead of deriving a value (session/macro/`fig_range` ops). They run once when called, are never stored in `objs`, and are skipped during recompute.
- Undo/redo keeps up to 100 JSON snapshots. `delete` cascades to dependents. Serialization is schema-v1 JSON (`serialize.py`) including id counters and macros so replay rebuilds identical ids.

### Operations (`ops/`)

- Each module in `ops/` registers operations with the `@op(name, family, params=[(name, type)], returns=..., doc=..., defaults=..., action=...)` decorator. `ops/__init__.py` imports every module; importing the package is what populates `REGISTRY`.
- Families by prefix: `fig_` session, `pt_` points, `ix_` intersections, `ln_`/`seg_`/`ray_`/`vec_` lines, `ci_`/`arc_`/`semi` circles and arcs, `pg_` polygons, `cn_` conics, `lo_` loci, `tf_` transforms, `ms_` measurements, `pr_` predicates, `cl_` classical constructions, `mc_` macros. Pure geometry helpers live in `geom.py`; ops raise structured errors from `errors.py` (`DegenerateError`, `NoIntersectionError`, etc.).
- State conventions: point `{"x", "y"}`; intersection point adds `branch`; measurement `{"value", "kind"}` (kind `"number"`); predicate `{"holds", "margin"}`; conic = implicit `coeffs` + sampled `branches`/`samples`; locus/curves are sampled polylines. Never emit NaN — raise a structured error for degenerate cases.
- Macro steps use `"$input"` for bound inputs and `"@i"` for earlier step outputs; `mc_list`/`mc_delete` etc. are actions.

### MCP surface (`mcp/server.py`)

- `GeometerServer` holds **one `Figure` per session**. The tool list is generated from `REGISTRY` (schema from `OpSpec.params`), plus session-aware `fig_*` wrappers (`_tool_fig_*`) and meta tools: `batch`, `catalog`, `check_relation`, `exact_check`, `drag_test`, `drag_test_many`, `snapshot`, `check_for_updates`. `META_NAMES` and `COMPACT_FAMILIES` control filtering.
- Transport is newline-delimited JSON-RPC on stdio (`initialize`, `ping`, `tools/list`, `tools/call`). A payload key `_image` (PNG bytes) is stripped from the JSON text result and appended as an MCP `image` content block. `GeometerError` subclasses map to `-32000` with a snake_case error code; caller-shape errors map to `-32602`; unknown exceptions are `-32603`.

### Relation language, drag-test, exact checking

- `rel/parse.py`: recursive-descent parser for relation strings — no `eval`. Functions: `dist`, `ang`, `ratio`, `area`, `x`, `y`; predicates: `collinear`, `concyclic`, `parallel`, `perp`, `equal_dist`, `midpoint`, `on`, `similar`, `congruent`; operators `+ - * / ^`, comparisons, `and`/`or`/`not`. Bare references are ids/labels only; `PA` juxtaposition is deliberately a parse error. `rel/evaluate.py` evaluates with tolerances.
- `drag.py` samples every parameter axis jointly (`PARAMETER_AXES`: free-point x/y and the scalar of constrained points), returns a `DragReport`. Invalid samples (construction incomplete) are excluded from the denominator, never counted as failures. Valid fraction < 50% marks `inconclusive`. The report wording contract is "holds on N/N valid samples", never "proved". Drag-test is pure: it restores the figure and returns a PNG of the worst valid sample. `exact` is accepted but intentionally unused per-sample.
- `exact.py` promotes current coordinates to sympy rationals/simple surds and returns status `verified`, `unavailable`, or `failed`. It is a check at the current configuration only — not a proof over free parameters.
- `render.py`: matplotlib Agg (no display); returns `(png_bytes, svg_text, summary_markdown)`. Uses fixed SVG hashsalt and metadata so renders are byte-deterministic. `updates.py` is the only network code and only runs on explicit `check_for_updates`.

### Plugins, skills, packaging

- `skills/` holds five `SKILL.md` folders (`get-started`, `geometer`, `construct`, `drag-test`, `show-figure`). `SKILL_NAMES` in `agents.py` lists them; tests check the packaged manifests point at them.
- `.claude-plugin/` (plugin + marketplace manifests), `.antigravity-plugin/plugin.json`, root `.mcp.json` (dev server via `uv run`), and `packaging/plugin/` (ChatGPT bundle template: `plugin.json`, `mcp.json`, `.codex-plugin/`). `packaging/launcher.py` is the PyInstaller entry point; `packaging/install_agents.py` is a thin shim over `geometer_mcp.agents`.
- `agents.py` (`geometer-agents` CLI) detects eight hosts, installs the server once, merges each host's MCP config with backups, and copies the skills; supports `--dry-run`, `--hosts`, `--no-install`, `--no-skills`, `--uninstall`, `--status`.

## Project rules and gotchas

- **Honesty contract is part of the product**: no "proved" claims anywhere (instructions, skills, docs, verdict strings); drag-test evidence must report total/valid/invalid/holds/fails/seed; exact mode must report `unavailable` honestly.
- Adding an operation requires: defining it with `@op` (with a docstring and correct family prefix — enforced by `tests/test_registry_integrity.py`), then updating the pinned registry set in `tests/test_catalog.py` (`EXPECTED` or `EXTRAS`) and regenerating `docs/catalog.md` from the `catalog` tool's markdown output. `tests/conftest.py` registers a test-only `test_double` op globally, which is why the registry tests include it.
- Version `0.2.0` is duplicated in `pyproject.toml`, `src/geometer_mcp/__init__.py`, `SERVER_VERSION` in `mcp/server.py`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.antigravity-plugin/plugin.json`, `uv.lock`, and the `packaging/plugin/` manifests (including `.codex-plugin/plugin.json`); `tests/test_catalog.py` compares `__version__` to pyproject and packaging tests compare manifests to pyproject. Bump all of them together and add a `CHANGELOG.md` entry.
- Branch indices for intersections are ordered by increasing x and are not tracked continuously across a drag; branch swaps under drag are documented behavior, not a bug.
- `docs/superpowers/specs/` and `plans/` are historical design records; the README's "Rules you must follow" section is the user-facing contract.
