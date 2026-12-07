# Geometer MCP — Design

Date: 2026-12-06
Status: draft for approval (rev 3 — full Geometer's-Sketchpad-class tool catalog)
Repo: provisional `geometer-mcp` (name TBD)

## 1. Intent

Give an LLM a headless dynamic-geometry scratchpad: a stateful construction graph
it can build up, measure, drag, and look at. The model should be able to test a
conjecture the way a human uses The Geometer's Sketchpad — construct the figure,
drag a free point, and see which relations survive — without a browser, GeoGebra,
or a human in the loop.

Why: the current options fit poorly.

- Math MCP servers are calculators; they have no figure, no dependencies, no drag.
- GeoGebra agent skills (GeoGebra-Studio, Math2GGB, GeoChat) generate human-facing
  pages and need a browser and the GeoGebra CDN.
- GCLC and Ritt–Wu provers are batch theorem provers with their own input languages.

None exposes a fast, stateful, model-native geometry sandbox that returns both
numbers and pictures. That is the gap this project fills.

## 2. Goals

- G1 — A figure persists across tool calls; objects have stable ids and optional labels.
- G2 — A Geometer's-Sketchpad-class catalog of about **150 operations**, generated
  from a single registry and grouped by prefix: points, intersections, lines,
  circles/arcs, polygons, conics, loci, transforms, measurements, predicates,
  classical constructions, macros.
- G3 — Measurements and geometric relations, including similarity and congruence.
- G4 — Drag-test: sample all parameters jointly, recompute, report survival counts,
  margins, and counterexamples, with a picture attached.
- G5 — Snapshot: PNG image for the model, SVG file for the user, plus a compact
  text summary.
- G6 — Exact-check hook (sympy) at the current configuration, best-effort.
- G7 — Save/load figures as JSON; reproducible examples.
- G8 — MCP server over stdio with one generated tool per operation, plus
  `batch`, `catalog`, `check_relation`, `drag_test`, `snapshot`.
- G9 — Tests, CI, and a README with two worked examples: the pentagon theorem and
  the 10–14–12 triangle similarity.

## 3. Non-goals (v1)

- No GUI, no 3D, no GeoGebra export.
- No automated theorem prover (GCLC/Wu) — only randomised drag evidence and an
  exact-check hook.
- No parametric symbolic proof ("true for all P").
- No browser or GeoGebra dependency.

## 4. Anti-goals

- A1 — Slow: a typical drag-test over ~2 s, or a tool call over ~200 ms.
- A2 — Opaque: answering "true" without sample count, margins, tolerance, and
  failure cases.
- A3 — Unusable API: inconsistent naming or schemas, or a catalog the model cannot
  discover. A large surface is fine if every tool is generated from one registry,
  named consistently, and listed by `catalog`.
- A4 — Blind: reporting success without an inspectable picture.
- A5 — Non-reproducible: figure state that cannot be serialised and replayed.

## 5. Constraints

- Development host is Windows; code must be portable.
- Python 3.13 is present with numpy, sympy, matplotlib, shapely.
- Network is restricted; minimise dependencies and avoid browser/CDN requirements.
- The Python MCP SDK is not installed. Vendor a small stdio JSON-RPC layer
  (~200 lines); the official SDK can be adopted later behind the same interface.
- Public repository, MIT licence (default; to confirm).
- Numeric core is float64. Exact mode is best-effort, not a guarantee.
- github.com is reachable; the `gh` CLI is not installed.

## 6. Approaches considered

- **A. Own headless engine (chosen).** A dependency graph, a large operation
  registry, measurements, drag sampling, snapshots. Fast, offline, model-native.
- **B. Drive real GeoGebra through a browser.** Huge vocabulary and drag built in,
  but browser + CDN + slow, state lives in a page, GPL. Future export adapter.
- **C. Wrap GCLC.** Rigorous Wu/area/Gröbner provers, but batch CLI, old binary,
  no drag. Future prove backend.

Decision: build A. B and C remain future adapters.

## 7. Decided design

### 7.1 Object model

A figure is a directed acyclic graph.

- Nodes: **parameters** and **derived objects** — point, line, segment, ray,
  vector, circle, arc, polygon, conic, locus.
- Parameters in v1: free points (`x`, `y`) and constrained points on an object
  (`t` or `angle`), one scalar each.
- Every object stores: `id`, `kind`, `label` (optional, unique), `deps`, `recipe`
  (operation + references), and cached numeric state.
- On parameter change, objects recompute in topological order.

### 7.2 Operation catalog

About 150 operations, one generated MCP tool each, grouped by prefix. Tier 1 is
the foundation; Tier 2 is classical; Tier 3 is the sampled-geometry layer.

#### fig — session and figure (12, Tier 1)

`fig_new`, `fig_load`, `fig_save`, `fig_export_json`, `fig_list`, `fig_delete`,
`fig_clear`, `fig_label`, `fig_range`, `fig_clone`, `fig_undo`, `fig_redo`

#### pt — points (22)

Tier 1: `pt_free`, `pt_on_line`, `pt_on_segment`, `pt_on_ray`, `pt_on_circle`,
`pt_on_arc`, `pt_midpoint`, `pt_centroid`, `pt_circumcenter`, `pt_incenter`,
`pt_excenter`, `pt_orthocenter`, `pt_nine_point_center`, `pt_foot`, `pt_division`,
`pt_arc_midpoint`, `pt_tangency`

Tier 2: `pt_fermat`, `pt_harmonic_conjugate`, `pt_inverse`, `pt_pole`,
`pt_random_on`

`pt_division(a,b,ratio,internal|external)` divides a segment; `pt_inverse` and
`pt_pole` are circle-inversion tools; `pt_tangency` returns the tangency point
from an external point.

#### ix — intersections (5)

Tier 1: `ix_line_line`, `ix_line_circle`, `ix_circle_circle` (each takes a branch
index where needed)

Tier 3: `ix_line_conic`, `ix_conic_conic`

#### ln — lines, segments, rays, vectors (16)

Tier 1: `ln_two_points`, `seg_two_points`, `ray_two_points`, `vec_two_points`,
`ln_parallel`, `ln_perpendicular`, `ln_perp_bisector`, `ln_angle_bisector`,
`ln_angle_bisector_ext`, `ln_at_angle`, `ln_tangent_at`, `ln_tangents_from`,
`ln_radical_axis`, `ln_centers`

Tier 2: `ln_common_tangents`, `ln_polar`

#### ci — circles and arcs (14)

Tier 1: `ci_center_point`, `ci_center_radius`, `ci_diameter`, `ci_through3`,
`ci_incircle`, `ci_excircle`, `ci_nine_point`, `arc_three_points`, `arc_minor`,
`arc_major`, `semicircle`

Tier 2: `ci_apollonius`, `ci_inverse`, `ci_tangent_two_lines`

#### pg — polygons and triangles (9, Tier 1)

`pg_points`, `pg_regular`, `pg_medial`, `pg_orthic`, `pg_intouch`, `pg_excentral`,
`pg_pedal`, `pg_convex_hull`, `pg_complementary`

`pg_regular(center, vertex, n)` builds the pentagon fixtures.

#### cn — conics (7, Tier 3)

`cn_ellipse`, `cn_parabola`, `cn_hyperbola`, `cn_through5`, `cn_center`,
`cn_tangent_at`, `cn_intersections`

Conics render by dense sampling in v1; their intersections are found numerically
and refined. They are the heaviest family and land last.

#### lo — loci and curves (5, Tier 3)

`lo_locus_point`, `lo_locus_line`, `lo_envelope`, `lo_function_graph`,
`lo_parametric`

`lo_locus_point(trace_point, parameter, range, samples)` returns a polyline object.

#### tf — transforms (6, Tier 1)

`tf_reflect`, `tf_rotate`, `tf_translate`, `tf_scale`, `tf_spiral`, `tf_invert`

Each takes an object (point, line, segment, circle, polygon) and the transform
parameters; `tf_translate` takes two points (no vector object is required).

#### ms — measurements (24, Tier 1)

`ms_distance`, `ms_length`, `ms_perimeter`, `ms_angle`, `ms_angle_lines`,
`ms_arc_measure`, `ms_area`, `ms_sector_area`, `ms_segment_area`, `ms_radius`,
`ms_diameter`, `ms_circumference`, `ms_ratio`, `ms_cross_ratio`, `ms_slope`,
`ms_coordinates`, `ms_polar`, `ms_power`, `ms_signed_area`,
`ms_point_line_distance`, `ms_median`, `ms_altitude`, `ms_bisector`,
`ms_distance_point_circle`

#### pr — predicates (16, Tier 1)

`pr_collinear`, `pr_concyclic`, `pr_conic`, `pr_parallel`, `pr_perpendicular`,
`pr_equal_length`, `pr_equal_angle`, `pr_similar`, `pr_congruent`, `pr_midpoint`,
`pr_on`, `pr_tangent`, `pr_concurrent`, `pr_harmonic`, `pr_between`, `pr_inside`

#### cl — classical constructions (4, Tier 2)

`cl_euler_line`, `cl_simson_line`, `cl_miquel_point`, `cl_spiral_center`

Many classical objects also appear as dedicated `pt_` / `ci_` / `pg_` ops
(centers, nine-point circle, orthic/medial/intouch/excentral/pedal triangles).

#### mc — macros (4, Tier 2)

`mc_define`, `mc_apply`, `mc_list`, `mc_delete`

A macro records a sequence of constructions with named inputs and replays it on
new objects — The Geometer's Sketchpad's custom tools.

#### meta tools (5)

`batch` (execute a list of tool calls in one round-trip), `catalog`,
`check_relation`, `drag_test`, `snapshot`

### 7.3 Measurements and predicates

- Measurements return a value, a residual/margin, and the tolerance used.
- Predicates return a boolean, a margin, and the tolerance used.
- `similar(a,b,c, a2,b2,c2)` and `congruent(...)` compare triangles by side lengths
  (similarity uses ratios, congruence uses absolute lengths).

### 7.4 Relations (expression language)

Relations are strings in a small, safe expression language, parsed server-side by
a recursive-descent parser. No `eval`.

- Atoms: numeric literals; object references by unique label (`P`, `A`, ...) or id
  (`p0`, `l1`, ...). Labels are auto-assigned on creation and must be unique.
- Measurement functions: `dist(a,b)`, `ang(a,b,c)`, `ratio(a,b,c,d)`, `area(poly)`,
  `x(p)`, `y(p)`.
- Predicates: `collinear`, `concyclic`, `parallel`, `perp`, `equal_dist`,
  `midpoint`, `on`, `similar`, `congruent`.
- Operators: `+ - * / ^`, comparisons `== <= >=`, boolean `and or not`,
  parentheses.
- No juxtaposition shorthand: a distance is written `dist(P,A)`, never `PA`.

Example: `dist(P,A) + dist(P,D) == dist(P,B) + dist(P,C) + dist(P,E)`.

### 7.5 Drag-test

- Parameters are the coordinates of free points and the scalar of each constrained
  point.
- A sample draws **all** parameters jointly and independently from their ranges.
  Default range: centred at the current value, half-width = 0.2 x the figure scale
  (bounding-box diagonal). A parameter may declare an absolute `range`; `drag_test`
  may override ranges for one call.
- Sample set: the centre; deterministic +/- perturbations along each parameter
  axis; seeded uniform random samples (default N = 200). No full grid.
- A sample is **valid** only if the whole construction completes: dependencies
  exist, intersections are real, branch indices resolve, no coincident points.
  Invalid samples are reported separately and excluded from the denominator; they
  are never counted as failures.
- Report: total / valid / invalid samples, holds, fails, max |residual|, min
  margin, worst valid sample, seed, valid fraction.
- If the valid fraction is below 50%, label the result **inconclusive**.
- Wording: never "proved". Either "holds on N/N valid samples within tolerance" or
  the counterexample(s). This is the honesty contract.
- `drag_test` is pure: it never commits a sampled configuration, and it returns a
  compact PNG of the worst valid sample (the counterexample if one exists,
  otherwise the current configuration), then restores the figure.

### 7.6 Snapshot

- matplotlib Agg → SVG (saved to disk) and PNG (returned as an MCP image block).
- Text summary: object list and coordinates. Measurements are **not** persistent
  state: `measure` is one-shot. A snapshot may display a requested list of
  measurements, evaluated at snapshot time.

### 7.7 MCP surface

- **One generated tool per operation** (about 150), named by family prefix, with a
  JSON schema generated from the registry and a description tied to the operation.
- `catalog` lists every tool with its signature; it is the discovery entry point.
- `batch` executes a list of calls in one round-trip (latency mitigation).
- `GEOMETER_COMPACT=1` exposes only the Tier-1 core plus the meta tools, for
  small-context clients. The default is the full catalog.
- Transport: stdio, JSON-RPC, `initialize` / `tools/list` / `tools/call`.
  Structured errors. No resources or prompts in v1.

### 7.8 Exact mode

`check_relation(exact=True)` re-evaluates the relation **exactly at the current
configuration** (optionally at a small, explicit set of samples). It is not a
symbolic proof over free parameters.

- Coordinates are sympy expressions. Exact checking applies when inputs are
  rational and intersections stay in Q or a simple radical extension.
- Supported: coordinate-polynomial relations (collinearity, concyclicity,
  parallelism, perpendicularity, equal products) and distance equalities reducible
  to polynomial form by squaring with sign checks. `simplify(expr) == 0` must
  decide; otherwise return "exact check unavailable".
- Exact mode is never run per drag sample.

### 7.9 Serialization

JSON schema v1:

```json
{
  "schema": 1,
  "objects": [
    {"id": "p0", "kind": "free_point", "label": "A", "x": 0, "y": 0},
    {"id": "p1", "kind": "point_on_circle", "dep": "c0", "t": 90, "range": [0, 180]}
  ],
  "relations": [],
  "metadata": {}
}
```

Stable ids, replayable construction order, optional ranges.

### 7.10 Errors and precision

- Construction tolerance: `1e-9`; drag tolerance: `1e-6` relative.
- Structured codes: `invalid_op`, `unknown_object`, `parse_error`,
  `no_intersection`, `degenerate`, `ambiguous`, `out_of_tolerance`,
  `exact_unavailable`, `not_supported`.
- Degenerate configurations must never silently produce NaN.

### 7.11 Worked examples (fixtures)

**Pentagon.** A regular pentagon $ABCDE$ on a circle of radius $R$; $P$ is a
`pt_on_circle` whose angle is restricted to the arc $BC$. Relation:

`dist(P,A) + dist(P,D) == dist(P,B) + dist(P,C) + dist(P,E)`

The arc restriction is essential: the relation is false elsewhere on the circle.

**10-14-12 triangle.** $B=(0,0)$, $C=(12,0)$, $A=(2,4\sqrt6)$. $E$ is the foot of the
internal bisector from $A$; $M$ is the midpoint of $BC$; the perpendicular to $AE$
through $B$ meets $AE$ at $D$; $S=BD\cap AM$. Check `pr_similar(M,S,E, M,A,B)` and
`dist(E,S) == 5/3`. The configuration is rigid, so this is a `check_relation` /
exact example, not a drag test.

## 8. Repository and delivery

- Public GitHub repository, MIT, provisional name `geometer-mcp`.
- Layout: `src/geometer_mcp/` with `ops/` split by family, `tests/`, `examples/`,
  `pyproject.toml`, `README.md`, `docs/`.
- CI: GitHub Actions on Ubuntu and Windows, Python 3.11–3.13, `ruff` + `pytest`.
- Entry points: console script `geometer-mcp`, and `python -m geometer_mcp`.
- README: install and MCP registration, catalog overview, and the two examples.

## 9. Testing

- Unit tests per operation against hand-computed cases.
- Intersection edge cases (tangent, disjoint, coincident); parser tests;
  serialisation round-trip.
- Property tests: random constructions preserve their defining invariants.
- Drag tests: validity accounting, arc-restricted sampling, counterexample
  detection, state restoration.
- Example tests: the pentagon theorem and the 10–14–12 similarity as fixtures.
- Protocol tests: `initialize` / `tools/list` / `tools/call` over a pipe, and
  `batch`.

## 10. Milestones

1. Kernel, operation registry, `fig` + point/line/circle basics, parser, tests.
2. Intersections, measurements, predicates, transforms, polygons.
3. Drag-test, snapshot, `check_relation`, `batch`, MCP tool generation.
4. Classical constructions: centers, classical triangles, radical axis,
   Apollonius, inversion/polar, macros.
5. Conics (sampled), loci, envelope, parametric curves.
6. Exact mode, serialisation, docs, examples, CI, `0.1.0`.

Rough size: a 4–6k-line Python project.

## 11. Open decisions for the human

- Repository name and owner (GitHub account or org).
- Public (default) or private.

## 12. Left to the builder

- Exact algorithms for intersections and branch selection, including conics.
- Sampling strategy and tolerances.
- Rendering aesthetics for the sampled families.
- Generated tool descriptions and prompt guidance.
- Test fixture design per operation.
- Packaging and release workflow.
