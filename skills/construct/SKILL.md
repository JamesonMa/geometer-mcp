---
name: construct
description: "Recipes for building common geometry figures with the geometer tools: triangles and centres, regular polygons, intersections, tangents, arcs, conics, transforms and macros."
---

# Construction recipes

Build the figure first, then measure or drag. Keep labels short and unique.

## A triangle and its centres

- Points: `pt_free` for A, B, C.
- Sides: `seg_two_points`; full lines: `ln_two_points`.
- Centroid: `pt_centroid`; circumcentre: `pt_circumcenter`; incentre:
  `pt_incenter`; orthocentre: `pt_orthocenter`; nine-point centre:
  `pt_nine_point_center`; excentre: `pt_excenter` with `which` A/B/C.
- Incircle: `ci_incircle`; nine-point circle: `ci_nine_point`.
- Medial/orthic/intouch/excentral/pedal triangles: `pg_medial`,
  `pg_orthic`, `pg_intouch`, `pg_excentral`, `pg_pedal`.
- Classical points: `pt_gergonne`, `pt_nagel`, `pt_mittenpunkt`, `pt_spieker`,
  `pt_symmedian`, `pt_isogonal_conjugate`, `pt_fermat`, the isodynamic points
  `pt_isodynamic(which=1|2)`, and the Brocard points `pt_brocard(which=1|2)`.
- Centres of similitude of two circles: `pt_similitude_center(c1, c2)` (external
  by default) and with `internal=true` for the internal centre.
- Radical centre of three circles: `pt_radical_center(c1, c2, c3)`.

## A regular n-gon with labelled vertices

`pg_regular(center, vertex, n)` returns the polygon as a point list. If you need
individual labelled vertices for a construction, put them on a circle and pin
their angles:

1. `pt_free` for the centre O and a radius point V.
2. `ci_center_point(center=O, through=V)` for the circle.
3. For each vertex angle, `pt_on_circle(circle, angle)`; label it.
4. Pin each fixed vertex's angle with `fig_range(ref, lo=angle, hi=angle)` so a
   drag does not rotate it. Note that `fig_range` on an on-circle point pins
   only its `angle`; the free points O and V remain drag parameters
   (translation and scale of the figure), because `fig_range` on a free point
   applies the same `[lo, hi]` interval to both x and y. A drag-test therefore
   still varies the centre, the radius point and the chosen vertex — test a
   similarity-invariant relation (as the pentagon theorem is), or account for
   that translation and scale when wording the result.

The Python API ships a tested `build_pentagon()` fixture that implements this
recipe for a regular pentagon; from MCP tools, build it as above.

## Intersections

- `ix_line_line(l1, l2)`
- `ix_line_circle(line, circle, branch=0|1)`
- `ix_circle_circle(c1, c2, branch=0|1)`
- `ix_line_conic(line, conic, branch)` and `ix_conic_conic(k1, k2, branch)`
  for sampled conics.

Branches are sorted by `(x, y)`. A tangent gives one point for both branches.

## Lines and circles from a construction

- Parallel/perpendicular: `ln_parallel(through, line)`,
  `ln_perpendicular(through, line)`.
- Angle bisectors: `ln_angle_bisector(vertex, a, c)` and the external version.
- Perpendicular bisector: `ln_perp_bisector(a, b)`.
- Tangent from an external point: `ln_tangents_from(p, circle)` (a line pair).
- Circle through three points: `ci_through3`; diameter: `ci_diameter`;
  centre-radius: `ci_center_radius`.
- Arc: `arc_three_points`, `arc_minor`, `arc_major`, or
  `arc_center_angles(center, r, start, end)`.

## Classical constructions

- `pt_orthopole(a, b, c, p, q)` — the orthopole of line pq for triangle abc.
- `cl_euler_line(a, b, c)` — centroid, orthocentre, circumcentre are collinear.
- `cl_simson_line(p, a, b, c)` — p must be on the circumcircle.
- `cl_miquel_point(a, b, c, d)` — quadrilateral Miquel point.
- `cl_spiral_center(a, b, a2, b2)` — direct spiral similarity centre.

## Conics and loci

- `cn_ellipse(center, a, b)`, `cn_parabola(focus, directrix)`,
  `cn_hyperbola(center, a, b)`, `cn_through5(points)`.
- `cn_center`, `cn_tangent_at`, `cn_intersections`.
- `lo_locus_point(trace, parameter, lo, hi, samples)` traces a point while a
  scalar point-on-object parameter moves.
- `lo_envelope(line, parameter, lo, hi, samples)` traces the envelope of a moving
  line.
- `lo_function_graph(coefficients, lo, hi)` and
  `lo_parametric(x_coefficients, y_coefficients, lo, hi)` take polynomial
  coefficient arrays.

## Macros

Record a repeated construction once and replay it:

```json
{"name": "mc_define", "args": {
  "name": "midcircle",
  "steps": [
    {"op": "pt_midpoint", "args": {"a": "$A", "b": "$B"}},
    {"op": "pt_midpoint", "args": {"a": "$B", "b": "$C"}},
    {"op": "pt_midpoint", "args": {"a": "$C", "b": "$A"}},
    {"op": "ci_through3", "args": {"a": "@0", "b": "@1", "c": "@2"}}
  ]
}}
```

`$NAME` is a bound input; `@i` is the object created by step i. Apply with
`mc_apply(name, bindings)`.
