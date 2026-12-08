# Geometer MCP

A headless dynamic-geometry scratchpad for language models: a stateful
construction graph you can build up, measure, drag, and look at. The model can
test a conjecture the way a person uses The Geometer's Sketchpad — construct the
figure, drag a free point, and see which relations survive — without a browser,
GeoGebra, or a human in the loop.

- **One registry, many tools.** ~150 operations across points, intersections,
  lines, circles, polygons, conics, loci, transforms, measurements, predicates,
  classical constructions and macros. Every MCP tool, JSON schema and catalog
  row is generated from the same `OpSpec` registry.
- **Drag-testing with honest evidence.** Sample every parameter jointly, drop
  configurations the construction cannot complete, and report holds, fails,
  margins, the worst sample and a PNG of it. The result never says "proved".
- **Pictures.** `snapshot` returns a PNG (for the model) plus an SVG (for a
  person) and a compact text summary.
- **Exact mode.** `check_relation(exact=True)` re-evaluates a relation exactly
  at the current configuration with sympy when the coordinates are small
  rationals or simple quadratic surds.

## Install

```bash
pip install -e .
```

Python 3.11–3.13. Dependencies: `numpy`, `matplotlib`, `sympy`.

## Register with Claude Code

```bash
claude mcp add geometer-mcp -- python -m geometer_mcp
```

The server speaks newline-delimited JSON-RPC 2.0 over stdio. Set
`GEOMETER_COMPACT=1` to expose only the core families (`fig`, `pt`, `ix`, `ln`,
`ci`, `ms`, `pr`) plus the meta tools, for small-context clients.

## Tool surface

The discovery entry point is the `catalog` tool. It lists every tool with its
signature and description. A generated snapshot lives in
[`docs/catalog.md`](docs/catalog.md).

The meta tools are:

| tool | purpose |
|---|---|
| `catalog` | list every tool with its signature |
| `batch` | run several tool calls in one round-trip |
| `check_relation` | evaluate a relation expression (optionally exactly) |
| `drag_test` | sample every parameter jointly and report survival |
| `snapshot` | PNG + SVG + text summary of the current figure |

Relations are strings in a small safe expression language. A distance is
written `dist(P, A)`, never `PA`. Supported measurement functions are `dist`,
`ang`, `ratio`, `area`, `x`, `y`; supported predicates are `collinear`,
`concyclic`, `parallel`, `perp`, `equal_dist`, `midpoint`, `on`, `similar`,
`congruent`.

## Two worked examples

### The pentagon theorem

`P` is a point on arc `BC` of a regular pentagon `ABCDE`. Then

```
dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)
```

The arc restriction is essential: the relation is false elsewhere on the
circle.

```python
from geometer_mcp.drag import drag_test
from geometer_mcp.fixtures import build_pentagon

figure = build_pentagon()
report = drag_test(
    figure,
    "dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)",
    n=200,
    seed=0,
)
print(report.valid, report.holds, report.fails)   # every valid sample holds
print(report.invalid)                            # 0
print(len(report.png))                           # a PNG of the worst sample
```

Dragging `P` over the whole circle instead gives `fails > 0` and a
counterexample in `report.worst`.

### The rigid 10–14–12 triangle

With `B=(0,0)`, `C=(12,0)`, `A=(2,4√6)`, `E` the internal-bisector foot, `M` the
midpoint of `BC`, `D` the foot from `B` to `AE`, and `S = BD ∩ AM`, the
configuration is rigid, so it is a `check_relation`/exact example rather than a
drag test.

```python
from geometer_mcp.exact import exact_check
from geometer_mcp.fixtures import build_triangle_10_14_12

figure = build_triangle_10_14_12()
print(exact_check(figure, "dist(E, S) == 5/3"))
# {'holds': True, 'status': 'verified', 'detail': ...}

print(exact_check(figure, "similar(M, S, E, M, A, B)"))
# {'holds': True, 'status': 'verified', 'detail': ...}
```

Both fixture builders are also exported as
[`examples/fig_pentagon.json`](examples/fig_pentagon.json) and
[`examples/fig_triangle.json`](examples/fig_triangle.json).

## The honesty contract

A drag-test never claims a proof. It reports:

- `total`, `valid`, `invalid`, `holds`, `fails`;
- `max_residual`, `min_margin`, and the worst valid sample;

and it labels the result `inconclusive` when the valid fraction is below 50%.
Invalid samples — failed constructions such as a line missing a circle — are
reported separately and never counted as failures. Wording is either "holds on
N/N valid samples within tolerance" or the counterexample.

Exact mode is one-shot at the current configuration. If the coordinates are not
representable as small rationals or simple quadratic surds, the status is
`unavailable`, never a guess.

## Python API

```python
from geometer_mcp.core import Figure

f = Figure()
a = f.call("pt_free", {"x": 0.0, "y": 0.0})
b = f.call("pt_free", {"x": 3.0, "y": 4.0})
print(f.call("ms_distance", {"a": a, "b": b}).state)
# {'value': 5.0, 'kind': 'number'}
```

Figures save to schema-v1 JSON and replay with stable ids:

```python
from geometer_mcp.serialize import save, load
save(f, "figure.json")
g = load("figure.json")
```

## Development

```bash
pip install -e ".[dev]"
ruff check src tests
pytest
```

CI runs the same commands on Ubuntu and Windows for Python 3.11–3.13. The
renderer uses the matplotlib Agg backend and never needs a display.

## License

MIT.
