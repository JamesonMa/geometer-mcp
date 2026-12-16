---
name: drag-test
description: Test a geometry conjecture by dragging every free parameter. Use for "is this always true", "does it survive", or any theorem check. Reports sample counts and counterexamples, never proofs.
---

# Drag-testing a conjecture

Use `drag_test` whenever the teacher asks whether a relation is true, always
true, or survives a deformation.

## The call

```json
{
  "expr": "dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)",
  "n": 200,
  "seed": 0,
  "tol": 1e-6,
  "ranges": {"p5": {"angle": [162.5, 233.5]}}
}
```

- `n` is the number of seeded random samples; the total also includes the centre
  and one ± perturbation per parameter axis.
- `ranges` overrides a parameter interval for this call. An object can also carry
  a range set by `fig_range` or by the fixture.
- `tol` is the tolerance on the relation residual (default `1e-6`), the same
  as `check_relation`.
- `png_path` saves the rendered worst-sample PNG to that path and echoes the
  absolute path as `png_path` in the response.

To test several relations on the same figure, call `drag_test_many` with
`exprs: [...]`; it returns one report per expression using the same `n`, `seed`
and `ranges`, and attaches the counterexample PNG of the first failing relation.

## What comes back

`total`, `valid`, `invalid`, `holds`, `fails`, `max_residual`, `min_margin`,
`worst`, `seed`, `valid_fraction`, `inconclusive`, `verdict`, and a PNG of the
worst valid sample. `verdict` is a ready-made honest sentence you can quote.

- `holds + fails == valid`
- `valid + invalid == total`
- An **invalid** sample is a construction that could not complete. It is not a
  failure and is excluded from the denominator.
- `worst` is the valid sample with the largest residual. If it fails, it is the
  counterexample. Show its PNG.
- `inconclusive` is true when fewer than half the samples are valid. Say so.

## How to word the answer

Say exactly one of:

- “Holds on N/N valid samples within tolerance (seed S).”
- “Fails on K of N valid samples. The worst counterexample is shown; max
  residual R.”
- “Inconclusive: only V of T samples were valid, so there is not enough
  evidence.”

Never say “proved”, “always true”, or “the theorem holds”. A drag-test is
evidence, not a proof.

## A good default investigation

1. Test at the current configuration with `check_relation`; report the residual.
2. Drag-test with the intended restriction (e.g. P on arc BC).
3. Widen the restriction to show why it matters; report the counterexample.
4. If the claim is rigid (no free parameters), use `exact_check` instead of a
   drag-test.
