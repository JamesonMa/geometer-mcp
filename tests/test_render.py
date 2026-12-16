"""Tests for the renderer.

The renderer is how the model *sees* the figure, so it must draw every kind
of object, keep the aspect ratio honest, and produce a stable picture.
"""

import math

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.render import render_snapshot

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def build_pentagon(radius=1.0):
    f = Figure()
    centre = f.call("pt_free", {"x": 0.0, "y": 0.0})
    ids = {}
    for name, angle in (
        ("A", 90.0),
        ("B", 162.0),
        ("C", 234.0),
        ("D", 306.0),
        ("E", 18.0),
    ):
        rad = math.radians(angle)
        p = f.call(
            "pt_free",
            {"x": radius * math.cos(rad), "y": radius * math.sin(rad)},
        )
        f.set_label(p.id, name)
        ids[name] = p.id
    circle = f.call("ci_center_point", {"center": centre.id, "through": ids["A"]})
    return f, ids, circle


def test_render_produces_a_png():
    f, _ids, _circle = build_pentagon()
    png, _svg, _summary = render_snapshot(f)
    assert png.startswith(PNG_MAGIC)
    assert len(png) > 1000


def test_render_produces_an_svg():
    f, _ids, _circle = build_pentagon()
    _png, svg, _summary = render_snapshot(f)
    assert "<svg" in svg
    assert svg.rstrip().endswith("</svg>")


def test_the_summary_lists_the_objects():
    f, _ids, _circle = build_pentagon()
    _png, _svg, summary = render_snapshot(f)
    for name in ("A", "B", "C", "D", "E"):
        assert name in summary
    assert "p0" in summary
    assert "free_point" in summary


def test_the_summary_gives_coordinates():
    f = Figure()
    a = f.call("pt_free", {"x": 1.5, "y": -2.5})
    f.set_label(a.id, "A")
    _png, _svg, summary = render_snapshot(f)
    assert "1.5" in summary
    assert "-2.5" in summary


def test_an_empty_figure_renders():
    f = Figure()
    png, svg, _summary = render_snapshot(f)
    assert png.startswith(PNG_MAGIC)
    assert "<svg" in svg


def test_rendering_is_deterministic():
    """The same figure must render to the same bytes, or a figure cannot be
    compared against a saved one."""
    f, _ids, _circle = build_pentagon()
    png1, svg1, summary1 = render_snapshot(f)
    png2, svg2, summary2 = render_snapshot(f)
    assert png1 == png2
    assert svg1 == svg2
    assert summary1 == summary2


def test_the_aspect_ratio_is_equal():
    """A figure distorted by the renderer would lie about the geometry."""
    from geometer_mcp.render import build_figure

    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 10.0, "y": 1.0})
    f.call("ln_two_points", {"a": a, "b": b})
    mfig, ax = build_figure(f)
    try:
        # ``get_aspect`` reports the numeric ratio; 1.0 is matplotlib's
        # representation of equal scaling. Check the effect instead of the
        # spelling: one data unit must be the same number of pixels in x and y.
        mfig.canvas.draw()  # the aspect-adjusted box is only final after a draw
        assert ax.get_aspect() == 1.0
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        box = ax.get_window_extent()
        assert box.width / (x1 - x0) == pytest.approx(box.height / (y1 - y0))
    finally:
        import matplotlib.pyplot as plt

        plt.close(mfig)


def test_the_size_is_configurable():
    f, _ids, _circle = build_pentagon()
    small = render_snapshot(f, size=(200, 150))[0]
    large = render_snapshot(f, size=(800, 600))[0]
    assert len(small) != len(large)


def test_labels_can_be_switched_off():
    f, _ids, _circle = build_pentagon()
    _png_on, svg_on, with_labels = render_snapshot(f, labels=True)
    _png_off, svg_off, without = render_snapshot(f, labels=False)
    assert "A" in with_labels
    for label in "ABCDE":
        assert f"<!-- {label} -->" in svg_on
        assert f"<!-- {label} -->" not in svg_off
    # the summary still names the objects even without drawn labels
    assert "free_point" in without


def test_measurements_can_be_displayed():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    f.set_label(a.id, "A")
    f.set_label(b.id, "B")
    _png, _svg, summary = render_snapshot(f, measurements=["dist(A, B)"])
    assert "4" in summary


def test_a_measurement_that_fails_does_not_break_the_render():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    f.set_label(a.id, "A")
    png, _svg, _summary = render_snapshot(f, measurements=["dist(A, Q)"])
    assert png.startswith(PNG_MAGIC)


def test_every_object_kind_renders_without_error():
    """The renderer must cope with every kind the engine can hold."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    f.call("pt_free", {"x": 1.0, "y": 1.0})

    f.call("ln_two_points", {"a": a, "b": b})
    f.call("seg_two_points", {"a": a, "b": b})
    f.call("ray_two_points", {"a": a, "b": b})
    f.call("vec_two_points", {"a": a, "b": b})
    f.call("ci_center_point", {"center": a, "through": b})
    f.call("ci_through3", {"a": a, "b": b, "c": c})
    f.call("arc_center_angles", {"center": a, "r": 2, "start": 0, "end": 90})
    f.call("pg_points", {"points": [a, b, c]})
    f.call("pt_midpoint", {"a": a, "b": b})
    f.call("ix_line_line", {"l1": f.call("ln_two_points", {"a": a, "b": b}).id, "l2": f.call("ln_two_points", {"a": a, "b": c}).id})
    f.call("ms_distance", {"a": a, "b": b})
    f.call("pr_collinear", {"a": a, "b": b, "c": c})

    png, svg, _summary = render_snapshot(f)
    assert png.startswith(PNG_MAGIC)
    assert "<svg" in svg


def test_a_line_list_renders():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    v = f.call("pt_free", {"x": 3.0, "y": 0.0})
    circle = f.call("ci_center_point", {"center": a, "through": v})
    p = f.call("pt_free", {"x": 6.0, "y": 0.0})
    f.call("ln_tangents_from", {"p": p, "circle": circle})
    png, _svg, _summary = render_snapshot(f)
    assert png.startswith(PNG_MAGIC)


def test_the_view_is_fitted_to_the_figure():
    """A figure far from the origin must still be drawn at a sensible size."""
    f = Figure()
    a = f.call("pt_free", {"x": 1000.0, "y": 2000.0})
    b = f.call("pt_free", {"x": 1004.0, "y": 2000.0})
    f.call("ln_two_points", {"a": a, "b": b})
    png, _svg, summary = render_snapshot(f)
    assert png.startswith(PNG_MAGIC)
    # the coordinates in the summary are the real ones
    assert "1000" in summary


def test_a_single_point_figure_renders():
    f = Figure()
    f.call("pt_free", {"x": 0.0, "y": 0.0})
    png, _svg, _summary = render_snapshot(f)
    assert png.startswith(PNG_MAGIC)


def test_coincident_points_do_not_break_the_view():
    f = Figure()
    a = f.call("pt_free", {"x": 1.0, "y": 1.0})
    b = f.call("pt_free", {"x": 1.0, "y": 1.0})
    f.call("pt_midpoint", {"a": a, "b": b})
    png, _svg, _summary = render_snapshot(f)
    assert png.startswith(PNG_MAGIC)


def test_the_summary_is_sorted_by_id():
    """A stable summary makes two figures comparable."""
    f = Figure()
    for i in range(5):
        f.call("pt_free", {"x": float(i), "y": 0.0})
    summary = render_snapshot(f)[2]
    ids = [line.split()[0] for line in summary.splitlines() if line.startswith("p")]
    assert ids == sorted(ids)


def test_conics_loci_and_point_lists_render():
    f = Figure()
    centre = f.call("pt_free", {"x": 0.0, "y": 0.0})
    other = f.call("pt_free", {"x": 1.0, "y": 0.0})
    first = f.call("cn_ellipse", {"center": centre, "a": 2.0, "b": 1.0})
    second = f.call("cn_ellipse", {"center": other, "a": 2.0, "b": 1.0})
    focus = f.call("pt_free", {"x": 0.0, "y": 3.0})
    d1 = f.call("pt_free", {"x": -1.0, "y": 2.0})
    d2 = f.call("pt_free", {"x": 1.0, "y": 2.0})
    directrix = f.call("ln_two_points", {"a": d1, "b": d2})
    f.call("cn_parabola", {"focus": focus, "directrix": directrix})
    f.call("lo_function_graph", {"coefficients": [0.0, 0.5, 1.0], "lo": -1.0, "hi": 1.0})
    f.call("cn_intersections", {"c1": first, "c2": second})
    png, _svg, _summary = render_snapshot(f)
    assert png.startswith(PNG_MAGIC)


def test_show_axes_keeps_the_frame_and_title_adds_a_caption():
    from geometer_mcp.render import build_figure

    f, _ids, _circle = build_pentagon()
    hidden, _ = build_figure(f)
    shown, _ = build_figure(f, title="Pentagon", show_axes=True)
    try:
        assert hidden.axes[0].axison is False
        assert shown.axes[0].axison is True
        assert shown.axes[0].get_title() == "Pentagon"
    finally:
        import matplotlib.pyplot as plt

        plt.close(hidden)
        plt.close(shown)


def test_circle_and_polygon_labels_are_drawn():
    f, ids, circle = build_pentagon()
    f.set_label(circle.id, "omega")
    poly = f.call("pg_points", {"points": [ids["A"], ids["B"], ids["C"]]})
    f.set_label(poly.id, "tri")

    _png, svg, _summary = render_snapshot(f, labels=True)

    assert "omega" in svg
    assert "tri" in svg
    _png_unlabelled, svg_without, _summary = render_snapshot(f, labels=False)
    assert "omega" not in svg_without


def test_line_and_conic_labels_are_drawn():
    f = Figure()
    a = f.call("pt_free", {"x": -3.0, "y": 0.0})
    b = f.call("pt_free", {"x": 3.0, "y": 0.0})
    line = f.call("ln_two_points", {"a": a, "b": b})
    f.set_label(line.id, "ell")
    conic = f.call("cn_ellipse", {"center": a, "a": 4.0, "b": 2.0})
    f.set_label(conic.id, "ellipseX")

    _png, svg, _summary = render_snapshot(f, labels=True)

    assert "ell" in svg
    assert "ellipseX" in svg
