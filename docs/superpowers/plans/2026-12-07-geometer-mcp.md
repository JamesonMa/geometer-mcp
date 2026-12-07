# Geometer MCP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a headless dynamic-geometry MCP server with a ~150-operation registry, drag-testing, snapshots, and exact-check hooks, so an LLM can construct figures, measure them, and test conjectures like a geometer's sketchpad.

**Architecture:** A directed acyclic dependency graph of figure objects recomputed topologically on parameter change. Every operation is registered once in an `OpSpec` registry; MCP tools, JSON schemas, the `catalog`, and serialization are all generated from that one registry. Relations are parsed by a safe recursive-descent parser into expression trees evaluated against the graph. Drag-testing samples all parameters jointly, excludes invalid constructions, and attaches a PNG of the worst sample.

**Tech Stack:** Python 3.13, numpy, matplotlib (Agg), sympy (exact mode only), pytest, ruff. No MCP SDK — a vendored ~200-line stdio JSON-RPC layer.

**Spec:** `docs/superpowers/specs/2026-12-06-geometer-mcp-design.md` (rev 3). The plan argues from the spec; executors read both.

## Global Constraints

- Repo root: `C:\Users\Administrator\geometer-mcp` (provisional name; rename on GitHub init is a one-line change).
- Python 3.11–3.13 compatible; developed on Windows 10, must pass on Ubuntu CI.
- Dependencies: `numpy`, `matplotlib`, `sympy` only (plus `pytest`, `ruff` as dev deps).
- Construction tolerance `1e-9`; drag tolerance `1e-6` relative; drag default N=200; valid-fraction floor 0.5 → "inconclusive".
- Object ids: `p0, p1, …`, `l0, …`, `c0, …`, `g0, …` (g = polygon), auto-incrementing per kind. Labels (`A`, `P`) optional, unique, case-sensitive.
- No `eval`/`exec` anywhere; relations parse via recursive descent only.
- Every drag-test result carries: total/valid/invalid/holds/fails, max|residual|, min margin, worst sample, seed, valid_fraction, and a PNG of the worst valid sample. Never the word "proved".
- Never return NaN: degenerate configs raise structured errors (`DegenerateError`, `NoIntersectionError`, `AmbiguousError`, `UnknownObjectError`, `ParseError`, `ExactUnavailableError`).

## Review Focus

- **Degenerate samples in drag-test** (coincident points, tangent circles, parallel lines): must be invalid, excluded from denominator, never counted as failure. Pinned by `tests/test_drag.py::test_degenerate_samples_excluded`.
- **Branch-index correctness** (`ix_line_circle`, `ix_circle_circle`, `pt_on_arc`): two-solution ops must be deterministic and serialised. Pinned by `tests/test_intersections.py::test_branch_index_roundtrip`.
- **Topological recompute after `fig_undo`/`fig_range` change**: derived objects must recompute, no stale caches. Pinned by `tests/test_graph.py::test_recompute_after_range_change`.
- **Relation parser robustness**: unknown label, division by zero, juxtaposition `PA` (must be rejected with `ParseError`). Pinned by `tests/test_parser.py::test_juxtaposition_rejected`.
- **`drag_test` purity**: figure state byte-identical (JSON) before and after. Pinned by `tests/test_drag.py::test_state_restored`.
- **MCP protocol framing**: Content-Length headers vs newline-delimited JSON — pin to newline-delimited (MCP stdio spec) with a framing test. Pinned by `tests/test_protocol.py::test_initialize_handshake`.
- **Tool-count invariant**: `len(tools/list) == registry size + 5 meta tools`; fails if any op lacks a schema. Pinned by `tests/test_mcp_server.py::test_every_op_has_tool`.

---

### Task 1: Scaffold, Figure graph, registry, fig + pt_free

**Files:**
- Create: `pyproject.toml`, `src/geometer_mcp/__init__.py`, `src/geometer_mcp/errors.py`, `src/geometer_mcp/core.py`, `src/geometer_mcp/registry.py`, `src/geometer_mcp/ops/__init__.py`, `src/geometer_mcp/ops/session.py`, `src/geometer_mcp/ops/points.py`
- Test: `tests/test_graph.py`, `tests/test_registry.py`, `tests/test_session.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `class Obj` with `id: str`, `kind: str`, `label: str | None`, `deps: tuple[str, ...]`, `params: dict`, `state: dict` (numeric cache).
  - `class Figure` with `objs: dict[str, Obj]`, `new_id(kind) -> str`, `add(obj) -> Obj`, `resolve(ref: str) -> Obj` (by id or label), `compute() -> None` (topological recompute; raises `DegenerateError`), `to_json() -> dict`, `from_json(d) -> Figure`.
  - `class OpSpec` with `name: str`, `family: str`, `params: list[tuple[str, str]]` (name, type), `deps: int` (arity), `fn: Callable[[Figure, dict], dict]` (returns state), `returns: str` (kind), `doc: str`.
  - `REGISTRY: dict[str, OpSpec]` + decorator `@op(name, family, params, returns, doc)` registering on import.
  - `session.py` ops: `fig_new() -> Figure`, `fig_list(f) -> list[dict]`, `fig_clear(f)`, `fig_delete(f, ref)`, `fig_label(f, ref, label)`, `fig_clone(f) -> Figure`, `fig_undo(f)` / `fig_redo(f)` (JSON snapshot stacks).

- [ ] **Step 1: Write failing tests**

```python
# tests/test_graph.py
def test_topological_recompute():
    f = Figure()
    a = f.add(Obj(id="p0", kind="free_point", deps=(), params={"x": 0.0, "y": 0.0}))
    # midpoint op registered by points.py
    f.call("pt_midpoint", {"a": "p0", "b": "p0"})  # placeholder — replaced once pt_midpoint exists in Task 2
    ...
def test_resolve_by_label():
    f = Figure(); f.add(Obj(id="p0", kind="free_point", deps=(), params={"x": 1.0, "y": 2.0}, label="A"))
    assert f.resolve("A").id == "p0"
def test_to_json_roundtrip():
    ...  # build small figure, to_json -> from_json -> to_json equal

# tests/test_session.py
def test_undo_restores_state():
    ...
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/ -v` → FAIL (module missing)

- [ ] **Step 3: Implement `errors.py`, `core.py`, `registry.py`, `session.py`**

`Figure.compute()` sorts `objs` by dependency depth (Kahn order) and calls each op's `fn`, storing `state`. `pt_free` and `pt_on_line`/`pt_on_circle` parameter nodes are inputs (no fn). Undo/redo push `to_json()` snapshots (cap 100).

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/ -v` → PASS

- [ ] **Step 5: Commit**

```bash
git init && git add -A && git commit -m "feat: figure graph, op registry, session ops"
```

---

### Task 2: Point ops (22)

**Files:**
- Create: `src/geometer_mcp/ops/points.py` (replace stubs)
- Test: `tests/test_points.py`

**Interfaces:**
- Consumes: `@op` decorator, `Figure.resolve`, `Figure.new_id` from Task 1.
- Produces: all 22 `pt_*` ops registered, each `fn(f, args) -> {"x": float, "y": float}`. `pt_division` params: `a, b, ratio, internal: bool`. `pt_random_on(obj, seed)` uses `random.Random(seed)`.

- [ ] **Step 1: Write failing tests** — hand-computed: `pt_midpoint((0,0),(2,4)) == (1,2)`; `pt_foot` of `(0,2)` on x-axis == `(0,0)`; `pt_division((0,0),(10,0),1/3,internal)` == `(2.5,0)`; `pt_circumcenter` of 3-4-5 triangle == midpoint of hypotenuse `(1.5,2)`; `pt_incenter` of triangle with sides 13,14,15 at expected coordinates (compute in test with formula).
- [ ] **Step 2: Run and confirm FAIL.**
- [ ] **Step 3: Implement** the 22 point ops. Centers (`circumcenter`, `incenter`, `orthocenter`, `centroid`, `nine_point_center`, `excenter`, `fermat`, `harmonic_conjugate`, `inverse`, `pole`) use standard closed forms; `pt_fermat` builds on the two equilateral triangles (returns `which: 1|2` param).
- [ ] **Step 4: Run and confirm PASS.**
- [ ] **Step 5: Commit** `feat: 22 point operations`.

---

### Task 3: Lines, intersections, circles, arcs (16 + 5 + 14)

**Files:**
- Create: `src/geometer_mcp/ops/lines.py`, `src/geometer_mcp/ops/intersections.py`, `src/geometer_mcp/ops/circles.py`
- Test: `tests/test_lines.py`, `tests/test_intersections.py`, `tests/test_circles.py`

**Interfaces:**
- Consumes: registry, points ops.
- Produces: line states `{"a": (x,y), "b": (x,y)}` (two defining points); circle states `{"center": (x,y), "r": float}`; arc states `{"center", "r", "start": angle, "end": angle}`. Intersection ops return `{"x","y","branch": int}`; params `branch: int = 0` for two-solution cases. `ln_tangents_from` returns a list of two lines → returns kind `line_list` (special state `{"lines": [...]}`).

- [ ] **Step 1: Failing tests** — `ix_line_line` of axes == `(0,0)`; `ix_line_circle` branch 0/1 of unit circle and x-axis == `(±1,0)` sorted; tangent case (1 solution, `branch=1` → `NoIntersectionError`? No: tangent returns the single point for both branches — pin: branch 1 raises `NoIntersectionError` only when discriminant < 0, tangent gives branch 0 == branch 1). `ln_tangents_from((0,0))` to circle center `(5,0)` r 3: tangent length 4, contact points computed exactly. `ln_radical_axis` of two unit circles offset on x-axis is vertical line x = 1/2... (compute: centers (0,0) r1 and (4,0) r1 → radical axis x=2).
- [ ] **Step 2: FAIL.** **Step 3: Implement.** **Step 4: PASS.** **Step 5: Commit** `feat: lines, intersections, circles, arcs`.

---

### Task 4: Expression parser + measurements + predicates + check_relation

**Files:**
- Create: `src/geometer_mcp/rel/parse.py`, `src/geometer_mcp/rel/evaluate.py`, `src/geometer_mcp/ops/measure.py`, `src/geometer_mcp/ops/predicates.py`, `src/geometer_mcp/rel/__init__.py`
- Test: `tests/test_parser.py`, `tests/test_measure.py`, `tests/test_predicates.py`

**Interfaces:**
- Consumes: figure graph, all op states from Tasks 1–3.
- Produces:
  - `parse(expr: str) -> Node` (AST of `Num | Ref | Call | Bin | Cmp | Bool`); raises `ParseError` on juxtaposition (`PA`), unknown function, unbalanced parens.
  - `evaluate(node, f: Figure) -> float | bool` with `dist, ang, ratio, area, x, y` callables; predicates `collinear, concyclic, parallel, perp, equal_dist, midpoint, on, similar, congruent`.
  - `check_relation(f, expr, exact=False) -> {"holds": bool, "residual": float, "tolerance": float, "margin": float}` (bool relations → residual = signed margin).
  - Measurement ops `ms_*` (24) and predicate ops `pr_*` (16) registered in the op registry too.

- [ ] **Step 1: Failing tests** — `parse("dist(P,A) + dist(P,D) == dist(P,B)")` evaluates True on a constructed fixture; `parse("PA")` raises `ParseError`; `parse("dist(P,A/")` raises `ParseError`; `pr_similar` on the 10-14-12 fixture's triangles; `ms_cross_ratio` hand-computed.
- [ ] **Step 2: FAIL.** **Step 3: Implement** recursive-descent grammar: `expr := cmp`; `cmp := bool ( ("=="|"<="|">=") bool )?`; `bool := not_ (("and"|"or") not_)*`; `term := factor (("+|-") factor)*`; `factor := unary (("*"|"/") unary)*`; `unary := "-"? power`; `power := primary ("^" unary)?`; `primary := NUM | REF | FUNC "(" args ")" | "(" expr ")"`. REF matches `[A-Za-z_][A-Za-z0-9_]*` resolved via `Figure.resolve`.
- [ ] **Step 4: PASS.** **Step 5: Commit** `feat: relation parser, measurements, predicates`.

---

### Task 5: Drag-test

**Files:**
- Create: `src/geometer_mcp/drag.py`
- Test: `tests/test_drag.py`

**Interfaces:**
- Consumes: `Figure.to_json/from_json`, `check_relation` from Task 4.
- Produces: `drag_test(f, expr, n=200, seed=0, tol=1e-6, ranges=None, exact=False) -> DragReport` where `DragReport` has fields `total, valid, invalid, holds, fails, max_residual, min_margin, worst: dict, seed, valid_fraction, inconclusive: bool, png: bytes`.

- [ ] **Step 1: Failing tests**
  - `test_degenerate_samples_excluded`: construct a figure where some samples make two lines parallel → invalid > 0, holds+fails == valid.
  - `test_state_restored`: `f.to_json()` before == after `drag_test`.
  - `test_pentagon_arc_relation_holds`: pentagon fixture (Task 10), `drag_test` with P's range = arc BC → holds == valid, valid_fraction ≥ 0.5.
  - `test_pentagon_fails_off_arc`: same relation, P range = full circle → fails > 0, worst sample returned.
  - `test_inconclusive_when_too_fragile`: tiny range where most samples break → `inconclusive is True`.
- [ ] **Step 2: FAIL.** **Step 3: Implement** — parameters = free points (x,y) + `point_on_*` scalars; default half-width `0.2 * bbox_diagonal`; samples = center + per-axis ±half-width + `n` seeded uniform; each sample: clone JSON, patch params, `compute()` (catch structured errors → invalid), evaluate; PNG from renderer stub (Task 6 provides `render_worst`; for now return `png=None` and the Task 6 test fills it — pin: `drag.py` imports `render.render_snapshot` lazily inside function).
- [ ] **Step 4: PASS** (png assertions deferred: mark `test_png_attached` as expected-fail until Task 6? No — fold Task 6 before Task 5. **Swap: render comes first.**)
- [ ] **Step 5: Commit.**

*(Order note: implement Task 6 before Task 5 if PNG is required in Task 5's tests; otherwise keep png=None and add `test_png_attached` in Task 6.)*

---

### Task 6: Renderer + snapshot

**Files:**
- Create: `src/geometer_mcp/render.py`
- Test: `tests/test_render.py`

**Interfaces:**
- Consumes: figure states from Tasks 1–3.
- Produces: `render_snapshot(f, labels=True, measurements=None, size=(800,600)) -> tuple[bytes_png, str_svg, str_summary]`. `summary` lists each object id/kind/label/coords. Also `render_worst(f)` alias used by drag-test.

- [ ] **Step 1: Failing test** — build the 10-14-12 fixture, render, assert PNG magic bytes `\\x89PNG`, SVG contains `<svg`, summary contains `E` and `S`; assert file writes to `tmp_path` without error; equal aspect (matplotlib `ax.set_aspect("equal")`).
- [ ] **Step 2: FAIL.** **Step 3: Implement** — matplotlib Agg; draw segments/circles/arcs/polylines by kind; points as dots + labels; optional measurement callouts.
- [ ] **Step 4: PASS.** **Step 5: Commit.**

*(Then re-run Task 5 with `test_png_attached` now passing.)*

---

### Task 7: Polygons + triangles (9) + classical constructions (4)

**Files:**
- Create: `src/geometer_mcp/ops/polygons.py`, `src/geometer_mcp/ops/classical.py`
- Test: `tests/test_polygons.py`, `tests/test_classical.py`

**Interfaces:**
- Produces: polygon state `{"pts": [(x,y)...]}`; `pg_regular(center, vertex, n)`; `pg_medial`, `pg_orthic`, `pg_intouch`, `pg_excentral`, `pg_pedal`, `pg_complementary`, `pg_convex_hull` (monotone chain). `cl_euler_line(a,b,c) -> line` through centroid & orthocenter; `cl_simson_line(p, a,b,c)`; `cl_miquel_point`; `cl_spiral_center`.

- [ ] **Step 1: Failing tests** — regular pentagon area = `5/2 * s^2 * cot(pi/5)` (from side computed in test); medial triangle vertices = midpoints; Euler line of 3-4-5 triangle passes through centroid `(1.5, 4/3)` (assert orthocenter is at right-angle vertex for right triangle → Euler line = line through midpoints... pin exact: orthocenter of 3-4-5 at the right angle `(0,0)`, centroid `(1.5,4/3)`, line through them; assert circumcenter `(1.5,2)` lies on it).
- [ ] **Step 2: FAIL.** **Step 3: Implement.** **Step 4: PASS.** **Step 5: Commit.**

---

### Task 8: Transforms (6) + macros (4) + fig_range/pt ranges

**Files:**
- Create: `src/geometer_mcp/ops/transforms.py`, `src/geometer_mcp/ops/macros.py`
- Test: `tests/test_transforms.py`, `tests/test_macros.py`

**Interfaces:**
- Produces: `tf_reflect(obj, center|line)`, `tf_rotate(obj, center, angle_deg)`, `tf_translate(obj, from, to)`, `tf_scale(obj, center, ratio)`, `tf_spiral(obj, center, angle, ratio)`, `tf_invert(obj, circle)` — transform any object kind (points, lines, circles, polygons; conics → post-v1, raise `NotSupportedError`). Macros: `mc_define(name, steps: list[dict])` stores a parameterised recipe; `mc_apply(name, bindings: dict) -> list[new ids]`.

- [ ] **Step 1: Failing tests** — reflect `(1,2)` across y-axis == `(-1,2)`; rotate `(1,0)` by 90° == `(0,1)`; scale by 2 doubles a segment length; macro "midpoint triangle then circumcircle" applied twice creates distinct objects.
- [ ] **Step 2: FAIL.** **Step 3: Implement.** **Step 4: PASS.** **Step 5: Commit.**

---

### Task 9: Serialization + undo wiring + ranges in JSON

**Files:**
- Create: `src/geometer_mcp/serialize.py` (moved out of core if needed)
- Test: `tests/test_serialize.py`

**Interfaces:**
- Produces: schema v1 per spec §7.9 with `range: [lo,hi]` on parameters; `save(f, path)`, `load(path) -> Figure`; stable-id replay (construction order preserved).

- [ ] **Step 1: Failing tests** — round-trip the pentagon fixture byte-identical; range survives; loading into a fresh Figure computes identical states (numeric allclose).
- [ ] **Step 2: FAIL.** **Step 3: Implement.** **Step 4: PASS.** **Step 5: Commit.**

---

### Task 10: Worked-example fixtures (pentagon + 10-14-12)

**Files:**
- Create: `examples/fig_pentagon.json`, `examples/fig_triangle.json`, `src/geometer_mcp/fixtures.py` (builders used by tests)
- Test: `tests/test_examples.py`

**Interfaces:**
- Produces: `build_pentagon(R=1.0) -> Figure` with `P` = `pt_on_circle` range `[angle(B)+eps, angle(C)-eps]`; `build_triangle_10_14_12() -> Figure`.

- [ ] **Step 1: Failing tests** — pentagon: all sides equal (max deviation < 1e-9), relation `dist(P,A)+dist(P,D)==dist(P,B)+dist(P,C)+dist(P,E)` residual < 1e-9 at center; triangle: `check_relation("dist(E,S) == 5/3")` holds; `pr_similar(M,S,E, M,A,B)` holds.
- [ ] **Step 2: FAIL.** **Step 3: Implement fixtures + export JSON.** **Step 4: PASS.** **Step 5: Commit.**

---

### Task 11: Exact mode (sympy)

**Files:**
- Create: `src/geometer_mcp/exact.py`
- Test: `tests/test_exact.py`

**Interfaces:**
- Produces: `exact_check(f, expr) -> {"holds": bool | None, "status": "verified"|"unavailable"|"failed", "detail": str}`. Rational-input path: convert figure to sympy; evaluate relation with `sp.simplify(expr) == 0`; distance equalities squared with sign guard (residual non-negative both sides). Non-rational inputs → `status="unavailable"`.

- [ ] **Step 1: Failing tests** — 10-14-12 fixture (all rational except `4√6`… note: y-coordinate is irrational — pin: exact mode supports Q(√6) via sympy surds; test `dist(E,S)==5/3` → `verified`); pentagon with `R=1` → `unavailable` (cos 36° not a simple surd in our coordinate generation — actually it is `(√5±1)/4`; pin: try and accept either, assert status in {"verified","unavailable"} and no exception). Degenerate → exception path.
- [ ] **Step 2: FAIL.** **Step 3: Implement.** **Step 4: PASS.** **Step 5: Commit.**

---

### Task 12: Conics (7) + loci (5)

**Files:**
- Create: `src/geometer_mcp/ops/conics.py`, `src/geometer_mcp/ops/loci.py`
- Test: `tests/test_conics.py`, `tests/test_loci.py`

**Interfaces:**
- Produces: conic state `{"foci": [(x,y)...], "params": {...}, "samples": [(x,y)...]}` (dense sample polyline for render/intersection); `ix_line_conic` / `ix_conic_conic` by sampling + Newton refinement, branch index over returned roots. Locus ops return polyline state `{"pts": [...]}` sampled over parameter range.

- [ ] **Step 1: Failing tests** — ellipse sum-of-distances invariant over samples < 1e-9; `ix_line_circle` parity for a degenerate conic (circle as ellipse) matches `ix_line_circle`; parabola focus/directrix definition check; `lo_locus_point` of midpoint of a segment as endpoint slides → segment of midpoints.
- [ ] **Step 2: FAIL.** **Step 3: Implement.** **Step 4: PASS.** **Step 5: Commit.**

---

### Task 13: MCP stdio server + tool generation + batch + catalog

**Files:**
- Create: `src/geometer_mcp/mcp/protocol.py`, `src/geometer_mcp/mcp/server.py`, `src/geometer_mcp/__main__.py`
- Test: `tests/test_protocol.py`, `tests/test_mcp_server.py`

**Interfaces:**
- Consumes: full `REGISTRY`, `check_relation`, `drag_test`, `render_snapshot`.
- Produces: newline-delimited JSON-RPC 2.0 over stdio; handles `initialize`, `notifications/initialized`, `tools/list`, `tools/call`. One tool per op: input schema generated from `OpSpec.params` (types `number|string|integer|boolean|array`), description = `OpSpec.doc`. Meta tools: `batch` (`{"calls": [{"tool":..., "args":...}]}` → list of results), `catalog` (markdown table), `check_relation`, `drag_test`, `snapshot`. Env `GEOMETER_COMPACT=1` filters to families `fig, pt, ix, ln, ci, ms, pr` + meta. `__main__` runs server; console script `geometer-mcp`.

- [ ] **Step 1: Failing tests**
  - `test_initialize_handshake`: spawn `python -m geometer_mcp`, send `initialize`, expect `protocolVersion: "2024-11-05"` + `serverInfo`.
  - `test_every_op_has_tool`: `len(tools/list) >= 145`; every registry op present; every schema has `properties`.
  - `test_construct_and_measure_via_mcp`: `tools/call pt_free` then `ms_distance` end-to-end over the pipe.
  - `test_batch_roundtrip`: one `batch` call doing 5 constructs returns 5 ok results.
  - `test_compact_filter`: env var → tool count < full count.
- [ ] **Step 2: FAIL.** **Step 3: Implement** protocol (read line, parse, dispatch; errors → JSON-RPC error with structured code) and server (session holds one `Figure`, per-call `fig_new` swaps).
- [ ] **Step 4: PASS.** **Step 5: Commit.**

---

### Task 14: Remaining registry fill — verify all 150 present

**Files:**
- Modify: `src/geometer_mcp/ops/*` (fill any gaps from catalog in spec §7.2)
- Test: `tests/test_catalog.py`

- [ ] **Step 1: Failing test** — `EXPECTED` set in test = the exact 150 names from spec §7.2; assert `set(REGISTRY) == EXPECTED` (diff printed on failure).
- [ ] **Step 2: FAIL** (until filled). **Step 3: Implement missing ops** (mechanical: `pt_tangency`, `pg_convex_hull`, `ln_common_tangents`, `ci_apollonius`, etc. — most already exist from earlier tasks; this catches stragglers). **Step 4: PASS.** **Step 5: Commit.**

---

### Task 15: CI, README, release 0.1.0

**Files:**
- Create: `.github/workflows/ci.yml`, `README.md`, `LICENSE`, `docs/catalog.md`
- Modify: `pyproject.toml` (version 0.1.0, console script)

- [ ] **Step 1: Write CI** — matrix {ubuntu, windows} × py {3.11,3.12,3.13}; `ruff check src tests`, `pytest`.
- [ ] **Step 2: Run locally** `ruff check . && pytest` → PASS.
- [ ] **Step 3: README** — install, `claude mcp add geometer-mcp -- python -m geometer_mcp`, catalog table (generated from `catalog` tool), the two examples with expected outputs, honesty contract section.
- [ ] **Step 4: Commit** `chore: CI, README, 0.1.0`.
- [ ] **Step 5: GitHub init** — ask user for repo name/visibility if still unanswered; `git remote add`, push `main`.

---

## Self-review notes

- **Spec coverage:** §7.1 graph → T1; §7.2 all families → T2,3,7,8,12,14; §7.3 → T4; §7.4 parser → T4; §7.5 drag → T5; §7.6 render → T6; §7.7 MCP → T13; §7.8 exact → T11; §7.9 serialization → T9; §7.10 errors → global + T3 edge tests; §7.11 examples → T10; §8–9 repo/tests/CI → T1, T15. No gaps found.
- **Ordering fix applied:** renderer (T6) must exist before drag PNG assertions; plan keeps drag's PNG test in T6 follow-up as noted.
- **Type consistency:** `Figure.resolve`, `OpSpec`, `check_relation`, state shapes pinned in T1/T3/T4 Interfaces blocks and reused verbatim later.
