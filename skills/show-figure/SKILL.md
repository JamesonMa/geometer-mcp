---
name: show-figure
description: "Render a geometer figure for the teacher: labelled PNG, optional SVG, and a markdown summary of coordinates and measurements."
---

# Showing the figure

The teacher should see the geometry, not only read numbers.

## Snapshot

Call `snapshot` with:

```json
{
  "labels": true,
  "measurements": ["dist(E, S)", "area(g0)"],
  "size": [900, 600],
  "include_svg": true
}
```

It returns an image block (PNG) and a text block with a markdown summary.

- The **PNG** is for the chat. Attach it and refer to labels explicitly
  (“the red point P on arc BC”).
- The **SVG** is for the teacher to save or print; include it only when asked.
- Add `"png_path"` and/or `"svg_path"` to save the picture straight to disk;
  the response echoes the absolute paths written. Use paths the teacher gave you.
- Add `"title"` for a short caption drawn above the figure (for example the
  problem name or “P on arc BC”).
- Add `"summary_path"` to write the markdown summary to a file alongside the
  picture.
- Add `"show_axes": true` when coordinates matter (coordinate geometry,
  function graphs) to draw an axes frame and light grid; leave it off for pure
  synthetic figures.
- The **summary** lists every object id, kind, label and high-precision
  formatted coordinates from the engine. These are formatted floating-point
  values, not symbolic values; use `exact_check` for exact claims at the
  current configuration.

## Presenting a result

1. Show the figure first.
2. List the measurements that matter, with units/degrees.
3. If you ran a drag-test, give the counts and show the counterexample image.
4. State the assumption that makes the test meaningful (for example, “P is
   restricted to arc BC”).
5. End with what is established and what is not. A drag-test is evidence; an
   exact check is one configuration; neither is a proof.

## Sizes and readability

- Use `size` around 900×600 for a single figure; larger only for dense figures.
- Keep labels on unless the figure becomes cluttered.
- Do not include a measurement that failed to evaluate; report the error instead.
- For two configurations (for example, on-arc vs off-arc), render two PNGs and
  label them in the text.
