---
name: get-started
description: Start here for any geometry task in this plugin. The workflow is construct, measure, show, then drag-test a conjecture and report the evidence honestly.
---

# Geometer — start here

You have a dynamic-geometry engine. Use it; do not answer a geometry question in
prose when the figure can be built.

## The loop

1. **Discover.** Call `catalog` once per conversation to see every operation and
   its signature. Do not guess tool names.
2. **Construct.** Create free points with `pt_free`, then lines with
   `ln_two_points`, circles with `ci_center_point`, and so on. Give objects short
   unique labels (`A`, `B`, `P`) so the teacher can follow.
3. **Measure.** Use `ms_*` for numbers, `pr_*` or `check_relation` for a single
   configuration.
4. **Show.** Call `snapshot` and attach the PNG. Put the measurements in the
   summary.
5. **Test a conjecture.** Use `drag_test`, not a second `check_relation`. For
   several relations at once use `drag_test_many`. Report total / valid /
   invalid / holds / fails, the seed, and the worst sample. If there is a
   counterexample, show its PNG.
6. **Check exactly only when coordinates allow.** `exact_check` decides the
   current configuration with sympy; report `unavailable` honestly.
7. **Say it honestly.** “Holds on N/N valid samples” or the counterexample.
   Never “proved”.

## First move for a textbook problem

If the problem names a classic configuration, look for a recipe in the
`construct` skill, or build it directly from points with `pt_free` and the
derived-point tools after calling `catalog`. Construct the named objects and
label them as the problem does; do not guess tool names.

## What “valid” and “invalid” mean

A sample is valid only if the whole construction completes. A line that misses a
circle, a degenerate triangle or a coincident point makes that sample **invalid**
— exclude it from the denominator, never count it as a failed relation. If fewer
than half the samples are valid, the answer is **inconclusive**.

## Updates

If the user asks whether Geometer is up to date, call `check_for_updates`.
If `update_available` is true, report the current and latest version and use
the response's `release_url` and `download_url` to explain how to update. If
this is the Windows ChatGPT desktop plugin, close ChatGPT, double-click
**Update Geometer.bat**, and reopen ChatGPT; on other hosts, point the user to
the latest release page or the host's plugin/skill update command.

## When a step fails

Report the structured error (`DegenerateError`, `NoIntersectionError`,
`UnknownObjectError`, …), say which construction failed and why, and ask for a
different configuration. Do not silently move a point to make it work.
