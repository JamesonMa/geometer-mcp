---
name: geometer
description: Use the geometer MCP tools to construct and measure a figure. Covers labels, ids, the operation families, relation expressions, and the exact-check hook.
---

# Geometer — core usage

## Objects and labels

- Every operation creates an object with a stable id (`p0`, `l1`, `c0`, `g0`).
- Labels are optional, unique and case-sensitive. Use them in relation strings.
- `fig_list` shows the objects; `fig_delete` removes an object and everything
  that depends on it; `fig_undo`/`fig_redo` move through history.
- A free point is a parameter. Moving it (`pt_move`) recomputes everything that
  depends on it.

## Operation families

| family | what it covers |
|---|---|
| `fig_` | session, labels, ranges, save/load, undo |
| `pt_` | free/constrained points, midpoints, centres, feet, division, tangency |
| `ix_` | line-line, line-circle, circle-circle, line-conic, conic-conic |
| `ln_`, `seg_`, `ray_`, `vec_` | two-point lines and derived lines |
| `ci_`, `arc_` | centre-point, centre-radius, diameter, through-3, incircle, arcs |
| `pg_` | polygons, regular n-gons, medial/orthic/intouch/excentral/pedal |
| `cn_` | ellipse, parabola, hyperbola, conic through five points |
| `lo_` | locus of a point/line, envelope, function graph, parametric curve |
| `tf_` | reflect, rotate, translate, scale, spiral, invert |
| `ms_` | distance, length, angle, area, radius, ratio, cross-ratio, slope, power |
| `pr_` | collinear, concyclic, parallel, perpendicular, similar, congruent, on |
| `cl_` | Euler line, Simson line, Miquel point, spiral centre |
| `mc_` | define/apply/list/delete macros |

Call `catalog` for the full list with signatures and descriptions.

To test whether a relation survives a deformation, use `drag_test` (see the
drag-test skill); to show the figure, use `snapshot` (see the show-figure
skill).

## Relation expressions

A relation is a string parsed by a small safe parser. Never write `PA` for the
distance; write `dist(P, A)`.

- Measurements: `dist(a,b)`, `ang(a,b,c)`, `ratio(a,b,c,d)`, `area(poly)`,
  `x(p)`, `y(p)`.
- Predicates: `collinear`, `concyclic`, `parallel`, `perp`, `equal_dist`,
  `midpoint`, `on`, `similar`, `congruent`.
- Operators: `+ - * / ^`, `== != <= >= < >`, `and or not`, parentheses.
- Example:
  `dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)`

`check_relation` returns `holds`, `residual`, `margin`, and `tolerance`. It is a
single-configuration check, not a proof.

## Exact checks

The `exact_check` tool (or `check_relation` with `exact=true`, or the Python
`exact_check` API) re-evaluates the current configuration with sympy. Status is
`verified`, `unavailable` or `failed`. Use it when the coordinates are small
rationals or simple quadratic surds; otherwise report `unavailable`, not a
guess.

## Branch indices

Two-solution intersections (`ix_line_circle`, `ix_circle_circle`, conic
intersections) return a `branch` number ordered by increasing `(x, y)`. The
branch is deterministic for a configuration but is not followed continuously
through a drag; if two points cross, the numbers can swap.
