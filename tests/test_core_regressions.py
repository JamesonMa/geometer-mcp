"""Regression tests for the core/MCP review findings C1-C29."""

from __future__ import annotations

import io
import json
import math

import matplotlib.pyplot as plt
import pytest

from geometer_mcp.core import Figure
from geometer_mcp.drag import drag_test
from geometer_mcp.errors import (
    DegenerateError,
    GeometerError,
    ParseError,
    UnknownObjectError,
)
from geometer_mcp.exact import exact_check
from geometer_mcp.mcp.server import GeometerServer, run_stdio
from geometer_mcp.rel.evaluate import RelationError, check_relation, evaluate
from geometer_mcp.rel.parse import parse
from geometer_mcp.render import build_figure, render_snapshot


def point(figure: Figure, x: float, y: float, label: str | None = None):
    obj = figure.call("pt_free", {"x": float(x), "y": float(y)})
    if label is not None:
        figure.set_label(obj.id, label)
    return obj


def polar(degrees: float, radius: float = 1.0):
    rad = math.radians(degrees)
    return radius * math.cos(rad), radius * math.sin(rad)


def call_handle(server: GeometerServer, name: str, arguments: dict | None = None):
    return server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        }
    )


# ---- C1: missing/null refs are rejected, never silently resolved ---------


def test_c1_missing_ref_raises_instead_of_resolving_unlabeled_object():
    f = Figure()
    a = point(f, 0.0, 0.0)
    point(f, 4.0, 0.0)
    with pytest.raises(UnknownObjectError):
        f.call("pt_midpoint", {"a": a})
    with pytest.raises(UnknownObjectError):
        f.call("fig_range", {"lo": -1.0, "hi": 1.0})
    with pytest.raises(UnknownObjectError):
        f.call("pt_move", {"x": 9.0, "y": 9.0})
    assert len(f.objs) == 2


def test_c1_null_ref_and_null_pointlist_element_are_rejected():
    f = Figure()
    a = point(f, 0.0, 0.0, "A")
    b = point(f, 4.0, 0.0, "B")
    with pytest.raises(UnknownObjectError):
        f.call("pt_midpoint", {"a": a, "b": None})
    with pytest.raises(UnknownObjectError):
        f.call("pg_points", {"points": [a, b, None]})


def test_c1_server_missing_ref_is_unknown_object_error_and_no_mutation():
    server = GeometerServer()
    server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    server.call_tool("pt_free", {"x": 4.0, "y": 0.0})
    response = call_handle(server, "fig_range", {"lo": -1.0, "hi": 1.0})
    assert response["error"]["code"] == -32000
    assert response["error"]["data"]["code"] == "unknown_object"
    assert "range" not in server.figure.objs["p0"].params
    response = call_handle(server, "pt_midpoint", {"a": "p0"})
    assert response["error"]["code"] == -32000
    assert response["error"]["data"]["code"] == "unknown_object"
    # after labeling everything, a missing ref is still a clean error, not KeyError 'x'
    server.call_tool("fig_label", {"ref": "p0", "label": "A"})
    server.call_tool("fig_label", {"ref": "p1", "label": "B"})
    response = call_handle(server, "pt_midpoint", {"a": "A"})
    assert response["error"]["code"] == -32000
    assert response["error"]["message"] != "'x'"


# ---- C2: exact angles are in degrees and never falsely verified ----------


def test_c2_exact_angle_uses_degrees():
    f = Figure()
    point(f, 0.0, 0.0, "A")
    point(f, 1.0, 0.0, "B")
    point(f, 0.0, 1.0, "C")
    assert check_relation(f, "ang(B,A,C) == 90")["holds"] is True
    assert exact_check(f, "ang(B,A,C) == 90")["holds"] is True
    assert exact_check(f, "ang(B,A,C) == 45")["holds"] is False
    assert exact_check(f, "ang(B,A,C) < 45")["holds"] is False


def test_c2_obtuse_angle_inequality_is_not_falsely_verified():
    f = Figure()
    point(f, 0.0, 0.0, "O")
    point(f, 1.0, 0.0, "P")
    point(f, -1.0, 2.0, "Q")
    assert check_relation(f, "ang(P,O,Q) < 45")["holds"] is False
    report = exact_check(f, "ang(P,O,Q) < 45")
    assert report["holds"] is False
    assert report["status"] == "verified"


# ---- C3: arc transforms keep the arc's sweep and orientation ------------


def test_c3_rotated_semicircle_midpoint_follows_the_arc():
    f = Figure()
    a = point(f, 1.0, 0.0)
    b = point(f, 0.0, 1.0)
    c = point(f, -1.0, 0.0)
    origin = point(f, 0.0, 0.0)
    arc = f.call("arc_three_points", {"a": a, "b": b, "c": c})
    rotated = f.call("tf_rotate", {"obj": arc, "center": origin, "angle": 150.0})
    assert rotated.state["ccw"] is True
    mid = f.call("pt_arc_midpoint", {"arc": rotated})
    assert mid.state["x"] == pytest.approx(-0.5, abs=1e-9)
    assert mid.state["y"] == pytest.approx(-math.sqrt(3) / 2, abs=1e-9)
    assert f.call("ms_arc_measure", {"arc": rotated}).state["value"] == pytest.approx(180.0)


def test_c3_reflected_arc_keeps_measure_and_midpoint():
    f = Figure()
    origin = point(f, 0.0, 0.0)
    arc = f.call(
        "arc_center_angles", {"center": origin, "r": 1.0, "start": 120.0, "end": 200.0}
    )
    m1 = point(f, 0.0, 0.0)
    m2 = point(f, 1.0, 0.0)
    mirror = f.call("ln_two_points", {"a": m1, "b": m2})
    reflected = f.call("tf_reflect", {"obj": arc, "mirror": mirror})
    assert reflected.state["ccw"] is False
    assert f.call("ms_arc_measure", {"arc": reflected}).state["value"] == pytest.approx(80.0)
    mid = f.call("pt_arc_midpoint", {"arc": reflected}).state
    expected = polar(-160.0)
    assert mid["x"] == pytest.approx(expected[0], abs=1e-9)
    assert mid["y"] == pytest.approx(expected[1], abs=1e-9)


def test_c3_clockwise_arc_survives_transform_and_renders_the_same_sweep():
    f = Figure()
    a = point(f, *polar(10.0))
    b = point(f, *polar(-30.0))
    c = point(f, *polar(-70.0))
    origin = point(f, 0.0, 0.0)
    arc = f.call("arc_three_points", {"a": a, "b": b, "c": c})
    assert arc.state["ccw"] is False
    moved = f.call("tf_rotate", {"obj": arc, "center": origin, "angle": 0.0})
    assert moved.state["ccw"] is False
    assert f.call("ms_arc_measure", {"arc": moved}).state["value"] == pytest.approx(80.0)
    fig, ax = build_figure(f)
    try:
        sweeps = [
            abs(patch.theta2 - patch.theta1)
            for patch in ax.patches
            if type(patch).__name__ == "Arc"
        ]
        assert len(sweeps) == 2
        assert all(sweep == pytest.approx(80.0, abs=1e-7) for sweep in sweeps)
    finally:
        plt.close(fig)


def test_c3_inverted_arc_state_is_complete_and_oriented():
    f = Figure()
    origin = point(f, 0.0, 0.0)
    p1 = point(f, 3.0, 0.0)
    p2 = point(f, 2.0, 1.0)
    p3 = point(f, 1.0, 0.0)
    arc = f.call("arc_three_points", {"a": p1, "b": p2, "c": p3})
    inversion = f.call("ci_center_radius", {"center": origin, "r": 1.0})
    image = f.call("tf_invert", {"obj": arc, "circle": inversion})
    assert "ccw" in image.state
    assert image.state["ccw"] is False
    assert f.call("ms_arc_measure", {"arc": image}).state["value"] == pytest.approx(180.0)
    mid = f.call("pt_arc_midpoint", {"arc": image}).state
    assert mid["x"] == pytest.approx(2.0 / 3.0, abs=1e-9)
    assert mid["y"] == pytest.approx(1.0 / 3.0, abs=1e-9)


# ---- C4: similar triangles work for any vertex labeling ------------------


def test_c4_similar_mirrored_labeling_agrees_with_congruent_and_exact():
    f = Figure()
    for name, (x, y) in (
        ("A", (0.0, 0.0)),
        ("B", (4.0, 0.0)),
        ("C", (0.0, 3.0)),
        ("D", (0.0, 0.0)),
        ("E", (0.0, 3.0)),
        ("F", (4.0, 0.0)),
    ):
        point(f, x, y, name)
    assert check_relation(f, "similar(A,B,C,D,E,F)")["holds"] is True
    assert exact_check(f, "similar(A,B,C,D,E,F)")["holds"] is True
    assert f.call("pr_similar", {"a": "A", "b": "B", "c": "C", "a2": "D", "b2": "E", "c2": "F"}).state["holds"] is True


# ---- C5/C6: tolerance is honored and drag tolerance is relative ----------


def test_c5_tolerance_applies_to_comparisons_and_predicates():
    f = Figure()
    point(f, 0.0, 0.0, "A")
    point(f, 5.0, 0.0, "B")
    report = check_relation(f, "dist(A, B) == 5.0000001", tolerance=1e-6)
    assert report["holds"] is True
    assert abs(report["residual"]) < report["tolerance"]

    g = Figure()
    point(g, 0.0, 0.0, "A")
    point(g, 4.0, 0.0, "B")
    point(g, 0.0, 3.0, "C")
    assert check_relation(g, "collinear(A,B,C)", tolerance=10.0)["holds"] is True
    pinned = {f.objs["p0"].id: {"x": [0.0, 0.0], "y": [0.0, 0.0]},
              f.objs["p1"].id: {"x": [5.0, 5.0], "y": [0.0, 0.0]}}
    report = drag_test(
        f, "dist(A, B) == 5.0000001", n=5, seed=0, tol=1e-6, ranges=pinned
    )
    assert report.holds == report.valid and report.fails == 0


def test_c6_drag_tolerance_is_relative_to_scale():
    tiny = Figure()
    o = point(tiny, 0.0, 0.0, "O")
    p = point(tiny, 1e-6, 0.0, "P")
    pinned = {
        o.id: {"x": [0.0, 0.0], "y": [0.0, 0.0]},
        p.id: {"x": [1e-6, 1e-6], "y": [0.0, 0.0]},
    }
    # residual 5e-7 is 33% of the distance: must fail
    report = drag_test(
        tiny, "dist(O, P) - 0.0000015", n=5, seed=0, tol=1e-6, ranges=pinned
    )
    assert report.fails == report.valid and report.holds == 0

    big = Figure()
    a = point(big, 0.0, 0.0, "A")
    b = point(big, 1e9, 0.0, "B")
    pinned_big = {
        a.id: {"x": [0.0, 0.0], "y": [0.0, 0.0]},
        b.id: {"x": [1e9, 1e9], "y": [0.0, 0.0]},
    }
    # residual 1e-3 relative to 1e9 is tiny: must hold
    report = drag_test(
        big, "dist(A, B) - 1000000000.001", n=5, seed=0, tol=1e-6, ranges=pinned_big
    )
    assert report.holds == report.valid and report.fails == 0


# ---- C7: concyclicity far from the origin --------------------------------


@pytest.mark.parametrize("offset", [0.0, 1e6, 1e9])
def test_c7_concyclic_is_stable_when_translated(offset):
    f = Figure()
    for index, name in enumerate(("A", "B", "C", "D")):
        x, y = polar(90.0 * index)
        point(f, offset + x, offset + y, name)
    assert check_relation(f, "concyclic(A,B,C,D)")["holds"] is True


# ---- C8: `on` honors the arc extent --------------------------------------


def test_c8_on_arc_rejects_the_opposite_semicircle():
    f = Figure()
    origin = point(f, 0.0, 0.0, "O")
    a = point(f, 1.0, 0.0, "A")
    b = point(f, -1.0, 0.0, "B")
    arc = f.call("ci_semicircle", {"a": a, "b": b})
    f.set_label(arc.id, "R")
    point(f, 0.0, 1.0, "Q")
    point(f, 0.0, -1.0, "W")
    assert check_relation(f, "on(Q,R)")["holds"] is True
    assert check_relation(f, "on(W,R)")["holds"] is False
    assert exact_check(f, "on(Q,R)")["holds"] is True
    assert exact_check(f, "on(W,R)")["holds"] is False
    assert f.call("pr_on", {"p": "Q", "obj": arc}).state["holds"] is True
    assert f.call("pr_on", {"p": "W", "obj": arc}).state["holds"] is False
    assert origin.id in f.objs


# ---- C9/C10: conic degeneracy --------------------------------------------


def test_c9_cn_through5_rejects_reducible_line_pair():
    f = Figure()
    ids = [point(f, x, y) for x, y in ((0, 0), (1, 0), (2, 0), (0, 1), (0, 2))]
    with pytest.raises(DegenerateError):
        f.call("cn_through5", {"points": ids})


def test_c10_coincident_conics_are_degenerate_not_hundreds_of_points():
    f = Figure()
    centre = point(f, 0.0, 0.0)
    ellipse = f.call("cn_ellipse", {"center": centre, "a": 2.0, "b": 1.0})
    with pytest.raises(DegenerateError):
        f.call("cn_intersections", {"c1": ellipse, "c2": ellipse})
    with pytest.raises(DegenerateError):
        f.call("ix_conic_conic", {"k1": ellipse, "k2": ellipse, "branch": 0})


# ---- C11: small-scale geometry uses relative tolerances ------------------


def test_c11_small_scale_intersection_projection_and_inversion():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 1e-6, 0.0)
    c = point(f, 0.0, 1e-6)
    l1 = f.call("ln_two_points", {"a": a, "b": b})
    l2 = f.call("ln_two_points", {"a": a, "b": c})
    hit = f.call("ix_line_line", {"l1": l1, "l2": l2})
    assert (hit.state["x"], hit.state["y"]) == pytest.approx((0.0, 0.0), abs=1e-12)
    foot = f.call("pt_foot", {"p": b, "line": l2})
    assert (foot.state["x"], foot.state["y"]) == pytest.approx((0.0, 0.0), abs=1e-12)
    circle = f.call("ci_center_radius", {"center": a, "r": 1.0})
    inv = f.call("pt_inverse", {"p": b, "circle": circle})
    assert inv.state["x"] == pytest.approx(1e6)


# ---- C12: vectors are drawn and transformed as vectors -------------------


def test_c12_vector_transform_keeps_endpoints_and_draws_arrow():
    f = Figure()
    start = point(f, 0.0, 0.0)
    end = point(f, 3.0, 1.0)
    offset = point(f, 2.0, 0.0)
    vector = f.call("vec_two_points", {"a": start, "b": end})
    moved = f.call("tf_translate", {"obj": vector, "from": start, "to": offset})
    assert moved.kind == "vector"
    assert moved.state["a"] == pytest.approx((2.0, 0.0))
    assert moved.state["b"] == pytest.approx((5.0, 1.0))
    assert moved.state["x"] == pytest.approx(3.0)
    assert moved.state["y"] == pytest.approx(1.0)
    fig, ax = build_figure(f)
    try:
        assert any(type(patch).__name__ == "FancyArrow" for patch in ax.patches)
    finally:
        plt.close(fig)


# ---- C13/C25: degenerate zero states and collinear triangles -------------


def test_c13_zero_radius_and_zero_line_states_raise():
    f = Figure()
    p = point(f, 1.0, 1.0)
    with pytest.raises(DegenerateError):
        f.call("ci_diameter", {"a": p, "b": p})
    circle = f.call("ci_center_radius", {"center": p, "r": 1.0})
    with pytest.raises(DegenerateError):
        f.call("tf_scale", {"obj": circle, "center": p, "ratio": 0.0})
    with pytest.raises(DegenerateError):
        f.call("tf_spiral", {"obj": circle, "center": p, "angle": 30.0, "ratio": 0.0})
    a = point(f, 0.0, 0.0)
    b = point(f, 1.0, 0.0)
    line = f.call("ln_two_points", {"a": a, "b": b})
    with pytest.raises(DegenerateError):
        f.call("tf_scale", {"obj": line, "center": a, "ratio": 0.0})
    c1 = f.call("ci_center_radius", {"center": a, "r": 1.0})
    c2 = f.call("ci_center_radius", {"center": a, "r": 2.0})
    with pytest.raises(DegenerateError):
        f.call("ln_centers", {"c1": c1, "c2": c2})


def test_c13_c25_collinear_triangle_constructions_raise():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 1.0, 0.0)
    c = point(f, 2.0, 0.0)
    for op in (
        "ci_incircle",
        "ci_excircle",
        "pt_incenter",
        "pt_excenter",
        "pt_fermat",
        "pt_nagel",
        "pt_spieker",
        "pt_symmedian",
        "pt_mittenpunkt",
        "pt_brocard",
    ):
        with pytest.raises(DegenerateError):
            f.call(op, {"a": a, "b": b, "c": c})


# ---- C14/C23: non-finite input and malformed stdio -----------------------


def test_c14_nan_and_infinity_are_rejected_and_never_emitted():
    server = GeometerServer()
    response = call_handle(server, "pt_free", {"x": float("nan"), "y": 0.0})
    assert response["error"]["code"] == -32602
    response = call_handle(server, "pt_free", {"x": float("inf"), "y": 0.0})
    assert response["error"]["code"] == -32602
    stream = io.BytesIO()
    line = (
        b'{"jsonrpc":"2.0","id":9,"method":"tools/call","params":'
        b'{"name":"pt_free","arguments":{"x":NaN,"y":0}}}\n'
    )
    run_stdio(GeometerServer(), io.BytesIO(line), stream)
    text = stream.getvalue().decode("utf-8")
    assert "NaN" not in text.split("parse error")[0]
    assert '"code": -32700' in text


def test_c14_overflowing_op_state_raises_instead_of_emitting_inf():
    f = Figure()
    with pytest.raises((DegenerateError, ValueError, TypeError)):
        f.call("ms_sector_area", {"r": 1e308, "angle": 90.0})


def test_c23_invalid_utf8_does_not_kill_stdio_loop():
    stream = io.BytesIO()
    payload = b"\xff\xfe\n" + b'{"jsonrpc":"2.0","id":5,"method":"ping","params":{}}\n'
    run_stdio(GeometerServer(), io.BytesIO(payload), stream)
    lines = [json.loads(line) for line in stream.getvalue().decode().splitlines()]
    assert len(lines) == 2
    assert lines[0]["error"]["code"] == -32700
    assert lines[1]["id"] == 5 and lines[1]["result"] == {}


# ---- C15: inversion of a line through the centre -------------------------


def test_c15_invert_line_through_centre_with_centre_as_endpoint():
    f = Figure()
    origin = point(f, 0.0, 0.0)
    q = point(f, 2.0, 0.0)
    line = f.call("ln_two_points", {"a": origin, "b": q})
    circle = f.call("ci_center_radius", {"center": origin, "r": 5.0})
    image = f.call("tf_invert", {"obj": line, "circle": circle})
    assert image.state["a"] == pytest.approx((0.0, 0.0))
    assert image.state["b"] == pytest.approx((2.0, 0.0))


# ---- C16: malformed relation operands are structured errors --------------


def test_c16_malformed_relation_operands_raise_relation_error():
    f = Figure()
    point(f, 0.0, 0.0, "A")
    with pytest.raises(RelationError):
        check_relation(f, "dist(A, 2)")
    with pytest.raises(RelationError):
        check_relation(f, "A + 1")
    with pytest.raises(RelationError):
        check_relation(f, "A")
    with pytest.raises(RelationError):
        drag_test(f, "dist(A, 2)", n=3)
    with pytest.raises(ZeroDivisionError):
        evaluate(parse("1 / (dist(A, A))"), f)


def test_c16_server_returns_structured_relation_errors_not_internal():
    server = GeometerServer()
    server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    response = call_handle(server, "check_relation", {"expr": "dist(p0, 2)"})
    assert response["error"]["code"] == -32000
    assert response["error"]["data"]["code"] == "relation_error"
    response = call_handle(server, "drag_test", {"expr": "dist(p0, 2)", "n": 3})
    assert response["error"]["code"] == -32000


# ---- C17: move/range reject derived and non-parameter objects ------------


def test_c17_pt_move_and_fig_range_reject_non_parameters():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 2.0, 0.0)
    mid = f.call("pt_midpoint", {"a": a, "b": b})
    with pytest.raises(DegenerateError):
        f.call("pt_move", {"p": mid, "x": 5.0, "y": 5.0})
    line = f.call("ln_two_points", {"a": a, "b": b})
    with pytest.raises(DegenerateError):
        f.call("fig_range", {"ref": line, "lo": 0.0, "hi": 1.0})


# ---- C18: loading without counters never collides ------------------------


def test_c18_loading_figure_without_or_with_stale_counters_is_safe():
    data = {
        "schema": 1,
        "objects": [
            {
                "id": "p0",
                "kind": "free_point",
                "op": "pt_free",
                "label": "A",
                "params": {"x": 0.0, "y": 0.0},
            }
        ],
        "metadata": {},
    }
    f = Figure.from_json(data)
    fresh = f.call("pt_free", {"x": 1.0, "y": 2.0})
    assert fresh.id == "p1"
    assert len(f.objs) == 2
    assert f.objs["p0"].label == "A"
    data["metadata"] = {"counters": {"p": 0}}
    g = Figure.from_json(data)
    fresh = g.call("pt_free", {"x": 1.0, "y": 2.0})
    assert fresh.id != "p0"
    assert len(g.objs) == 2


# ---- C19: pointlist shape and unknown parameters -------------------------


def test_c19_string_pointlist_and_unknown_params_are_rejected():
    f = Figure()
    a = point(f, 0.0, 0.0, "A")
    point(f, 1.0, 0.0, "B")
    point(f, 0.0, 1.0, "C")
    with pytest.raises(TypeError):
        f.call("pg_points", {"points": "ABC"})
    with pytest.raises(TypeError):
        f.call("pt_free", {"x": 1.0, "y": 2.0, "typo": 99})
    assert a.params == {"x": 0.0, "y": 0.0}


# ---- C20: exact honesty --------------------------------------------------


def test_c20_exact_division_by_zero_is_unavailable_not_verified():
    f = Figure()
    point(f, 0.0, 0.0, "A")
    point(f, 1.0, 0.0, "B")
    report = exact_check(f, "1/0 == 1")
    assert report["status"] == "unavailable"
    assert report["holds"] is None
    assert exact_check(f, "1/0 != 1")["status"] == "unavailable"


def test_c20_exact_detail_matches_nonzero_residual():
    f = Figure()
    point(f, 0.0, 0.0, "A")
    report = exact_check(f, "2+2")
    assert report["status"] == "verified"
    assert report["holds"] is False
    assert "non-zero" in report["detail"]


# ---- C21/C22/C24: misc low-severity fixes --------------------------------


def test_c21_pt_random_on_stays_on_arc_and_segment():
    f = Figure()
    a = point(f, 1.0, 0.0)
    b = point(f, 0.0, 1.0)
    c = point(f, -1.0, 0.0)
    arc = f.call("arc_three_points", {"a": a, "b": b, "c": c})
    for seed in range(25):
        p = f.call("pt_random_on", {"obj": arc, "seed": seed}).state
        assert p["y"] >= -1e-12
    s1 = point(f, 0.0, 0.0)
    s2 = point(f, 1.0, 0.0)
    segment = f.call("seg_two_points", {"a": s1, "b": s2})
    for seed in range(25):
        p = f.call("pt_random_on", {"obj": segment, "seed": seed}).state
        assert -1e-12 <= p["x"] <= 1.0 + 1e-12
        assert p["y"] == pytest.approx(0.0, abs=1e-12)


def test_c22_snapshot_summary_reports_bare_object_reference_as_error():
    f = Figure()
    point(f, 1.0, 2.0, "P")
    _png, _svg, summary = render_snapshot(f, measurements=["P", "dist(P, P)"])
    lines = summary.splitlines()
    assert any("`P`: error:" in line for line in lines)
    assert any("`dist(P, P)`: 0" in line for line in lines)


def test_c24_harmonic_predicate_handles_non_collinear_points():
    f = Figure()
    a = point(f, 0.0, 0.0, "A")
    b = point(f, 1.0, 0.0, "B")
    c = point(f, 2.0, 0.0, "C")
    d = point(f, 0.0, 1.0, "D")
    result = f.call("pr_harmonic", {"a": a, "b": b, "c": c, "d": d}).state
    assert result["holds"] is False
    assert result["margin"] <= 0.0


# ---- C26-C29: parameter validation, parser, server, counters -------------


def test_c26_which_bounds_and_parameter_validation():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 4.0, 0.0)
    c = point(f, 0.0, 4.0)
    with pytest.raises(DegenerateError):
        f.call("pt_fermat", {"a": a, "b": b, "c": c, "which": 3})
    circle = f.call("ci_center_point", {"center": a, "through": b})
    with pytest.raises(DegenerateError):
        f.call("pt_tangency", {"p": point(f, 9.0, 0.0), "circle": circle, "which": 2})
    segment = f.call("seg_two_points", {"a": a, "b": b})
    ray = f.call("ray_two_points", {"a": a, "b": b})
    arc = f.call("arc_center_angles", {"center": a, "r": 1.0, "start": 0.0, "end": 90.0})
    for opname, args in (
        ("pt_on_segment", {"seg": segment, "t": -1.0}),
        ("pt_on_segment", {"seg": segment, "t": 2.0}),
        ("pt_on_ray", {"ray": ray, "t": -1.0}),
        ("pt_on_arc", {"arc": arc, "t": 2.0}),
    ):
        with pytest.raises(DegenerateError):
            f.call(opname, args)
    with pytest.raises(DegenerateError):
        f.call("arc_minor", {"circle": circle, "a": b, "b": b})
    with pytest.raises(DegenerateError):
        f.call("pg_regular", {"center": a, "vertex": a, "n": 4})
    q1 = point(f, 2.0, 2.0)
    p1 = point(f, 0.0, 0.0)
    p2 = point(f, 1.0, 0.0)
    with pytest.raises(DegenerateError):
        f.call("cl_spiral_center", {"a": p1, "b": p2, "a2": q1, "b2": q1})


def test_c26_full_circle_arc_is_consistent_between_measure_and_points():
    f = Figure()
    centre = point(f, 0.0, 0.0)
    arc = f.call(
        "arc_center_angles", {"center": centre, "r": 1.0, "start": 30.0, "end": 30.0}
    )
    assert f.call("ms_arc_measure", {"arc": arc}).state["value"] == pytest.approx(360.0)
    mid = f.call("pt_arc_midpoint", {"arc": arc}).state
    assert mid["x"] == pytest.approx(-math.cos(math.radians(30.0)), abs=1e-9)
    assert mid["y"] == pytest.approx(-math.sin(math.radians(30.0)), abs=1e-9)


def test_c27_scientific_notation_parses_and_evaluates():
    assert parse("dist(A,B) == 2e-6").kind == "compare"
    f = Figure()
    assert check_relation(f, "2e-6 == 0.000002")["holds"] is True


def test_c28_error_data_codes_follow_the_spec():
    server = GeometerServer()
    response = call_handle(server, "no_such_tool", {})
    assert response["error"]["data"]["code"] == "invalid_op"
    server.call_tool("pt_free", {"x": 0.0, "y": 0.0})
    response = call_handle(
        server, "ln_two_points", {"a": "p0", "b": "p0"}
    )
    assert response["error"]["data"]["code"] == "degenerate"
    response = call_handle(server, "pt_midpoint", {"a": "missing", "b": "p0"})
    assert response["error"]["data"]["code"] == "unknown_object"


def test_c29_failed_call_rolls_back_id_counter():
    f = Figure()
    point(f, 0.0, 0.0)
    a = point(f, 1.0, 0.0)
    with pytest.raises(DegenerateError):
        f.call("ln_two_points", {"a": a, "b": a})
    nxt = point(f, 2.0, 0.0)
    assert nxt.id == "p2"
    b = f.objs["p1"]
    line = f.call("ln_two_points", {"a": f.objs["p0"], "b": b})
    assert line.id == "l0"


def test_c29_locus_with_locus_trace_and_drag_bare_ref_are_clean_errors():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 2.0, 0.0)
    line = f.call("ln_two_points", {"a": a, "b": b})
    slider = f.call("pt_on_line", {"line": line, "t": 0.5})
    graph = f.call("lo_function_graph", {"coefficients": [0.0, 1.0], "lo": 0.0, "hi": 1.0})
    with pytest.raises(DegenerateError):
        f.call("lo_locus_point", {"trace": graph, "parameter": slider, "lo": 0, "hi": 1})
    with pytest.raises(GeometerError):
        drag_test(f, "A", n=3)


def test_c29_file_and_relation_low_level_errors_are_caller_shape():
    server = GeometerServer()
    response = call_handle(server, "fig_load", {"path": "/no/such/figure.json"})
    assert response["error"]["code"] == -32602
    stream = io.BytesIO()
    run_stdio(GeometerServer(), io.BytesIO(b"not json\n"), stream)
    assert json.loads(stream.getvalue().decode())["error"]["code"] == -32700


def test_c29_angle_between_lines_and_inside_margin():
    f = Figure()
    a = point(f, 0.0, 0.0)
    b = point(f, 1.0, 0.0)
    c = point(f, -1.0, 0.0)
    l1 = f.call("ln_two_points", {"a": a, "b": b})
    l2 = f.call("ln_two_points", {"a": a, "b": c})
    assert f.call("ms_angle_lines", {"l1": l1, "l2": l2}).state["value"] == pytest.approx(0.0)

    g = Figure()
    p0 = point(g, 0.0, 0.0)
    p1 = point(g, 4.0, 0.0)
    p2 = point(g, 0.0, 4.0)
    outside = point(g, 5.0, 5.0)
    inside = point(g, 1.0, 1.0)
    edge = point(g, 2.0, 2.0)
    far = g.call("pr_inside", {"p": outside, "poly": [p0, p1, p2]}).state
    assert far["holds"] is False
    assert far["margin"] == pytest.approx(-6.0 / math.sqrt(2.0), abs=1e-9)
    assert g.call("pr_inside", {"p": inside, "poly": [p0, p1, p2]}).state["holds"] is True
    assert g.call("pr_inside", {"p": edge, "poly": [p0, p1, p2]}).state["holds"] is True


def test_c19_parse_error_is_still_raised_for_bad_syntax():
    with pytest.raises(ParseError):
        parse("dist(A, B")
