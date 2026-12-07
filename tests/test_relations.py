"""Tests for the relation language applied to real figures.

The pentagon theorem is the flagship: the expression
``dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)`` must be
accepted, evaluated, and reported honestly.
"""

import math

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import GeometerError, ParseError
from geometer_mcp.rel import check_relation, evaluate, parse

TOL = 1e-9

PENTAGON_ANGLES = {"A": 90.0, "B": 162.0, "C": 234.0, "D": 306.0, "E": 18.0}


def build_pentagon(radius=1.0):
    f = Figure()
    centre = f.call("pt_free", {"x": 0.0, "y": 0.0})
    ids = {}
    for name, angle in PENTAGON_ANGLES.items():
        rad = math.radians(angle)
        p = f.call(
            "pt_free",
            {"x": radius * math.cos(rad), "y": radius * math.sin(rad)},
        )
        f.set_label(p.id, name)
        ids[name] = p.id
    circle = f.call("ci_center_point", {"center": centre.id, "through": ids["A"]})
    return f, ids, circle


def test_the_pentagon_theorem_as_an_expression():
    f, _ids, circle = build_pentagon()
    p = f.call("pt_on_circle", {"circle": circle.id, "angle": 198.0})
    f.set_label(p.id, "P")
    expr = "dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)"
    report = check_relation(f, expr)
    assert report["holds"] is True
    assert abs(report["residual"]) < 1e-9


def test_the_pentagon_theorem_holds_for_every_point_on_the_arc():
    f, _ids, circle = build_pentagon()
    template = (
        "dist({p}, A) + dist({p}, D) == dist({p}, B) + dist({p}, C) + dist({p}, E)"
    )
    for angle in (162.0, 175.0, 190.0, 198.0, 210.0, 225.0, 234.0):
        p = f.call("pt_on_circle", {"circle": circle.id, "angle": angle})
        report = check_relation(f, template.format(p=p.id))
        assert report["holds"] is True, f"failed at {angle}"


def test_the_pentagon_theorem_fails_off_the_arc():
    f, _ids, circle = build_pentagon()
    template = (
        "dist({p}, A) + dist({p}, D) == dist({p}, B) + dist({p}, C) + dist({p}, E)"
    )
    failures = 0
    for angle in (0.0, 45.0, 90.0, 306.0, 350.0):
        p = f.call("pt_on_circle", {"circle": circle.id, "angle": angle})
        report = check_relation(f, template.format(p=p.id))
        if not report["holds"]:
            failures += 1
            assert report["residual"] != 0
    assert failures > 0


def test_a_failing_relation_reports_the_residual():
    f, _ids, circle = build_pentagon()
    p = f.call("pt_on_circle", {"circle": circle.id, "angle": 45.0})
    expr = f"dist({p.id}, A) == dist({p.id}, B)"
    report = check_relation(f, expr)
    assert report["holds"] is False
    assert abs(report["residual"]) > 1e-9
    assert report["margin"] < 0


def test_check_relation_reports_the_expression_it_checked():
    f, _ids, _ = build_pentagon()
    report = check_relation(f, "dist(A, B) == 1")
    assert report["expression"] == "dist(A, B) == 1"
    assert report["tolerance"] == 1e-9


def test_the_check_relation_operation_runs():
    f, _ids, circle = build_pentagon()
    p = f.call("pt_on_circle", {"circle": circle.id, "angle": 198.0})
    f.set_label(p.id, "P")
    expr = "dist(P, A) + dist(P, D) == dist(P, B) + dist(P, C) + dist(P, E)"
    result = f.call("check_relation", {"expr": expr})
    assert result.state["holds"] is True


def test_a_relation_can_use_object_ids_as_well_as_labels():
    f, ids, _ = build_pentagon()
    a, b = ids["A"], ids["B"]
    assert check_relation(f, f"dist({a}, {b}) == dist(A, B)")["holds"] is True


def test_the_triangle_similarity_as_an_expression():
    f = Figure()
    b = f.call("pt_free", {"x": 0.0, "y": 0.0})
    c = f.call("pt_free", {"x": 12.0, "y": 0.0})
    a = f.call("pt_free", {"x": 2.0, "y": 4 * math.sqrt(6)})
    for obj, name in ((a, "A"), (b, "B"), (c, "C")):
        f.set_label(obj.id, name)

    bisector = f.call("ln_angle_bisector", {"vertex": a.id, "a": b.id, "c": c.id})
    bc = f.call("ln_two_points", {"a": b.id, "b": c.id})
    e = f.call("ix_line_line", {"l1": bisector.id, "l2": bc.id})
    f.set_label(e.id, "E")
    m = f.call("pt_midpoint", {"a": b.id, "b": c.id})
    f.set_label(m.id, "M")
    d = f.call("pt_foot", {"p": b.id, "line": bisector.id})
    bd = f.call("ln_two_points", {"a": b.id, "b": d.id})
    am = f.call("ln_two_points", {"a": a.id, "b": m.id})
    s = f.call("ix_line_line", {"l1": bd.id, "l2": am.id})
    f.set_label(s.id, "F")

    # the similarity itself
    assert check_relation(f, "similar(M, F, E, M, A, B)")["holds"] is True
    # and the length EF
    assert check_relation(f, "dist(E, F) == 5 / 3")["holds"] is True


def test_the_ratio_form_of_the_similarity():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 3.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 4.0})
    d = f.call("pt_free", {"x": 0.0, "y": 0.0})
    e = f.call("pt_free", {"x": 6.0, "y": 0.0})
    g = f.call("pt_free", {"x": 0.0, "y": 8.0})
    assert check_relation(
        f, f"ratio({a.id}, {b.id}, {a.id}, {c.id}) == ratio({d.id}, {e.id}, {d.id}, {g.id})"
    )["holds"] is True


def test_a_boolean_predicate_relation():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 3.0})
    assert check_relation(f, f"collinear({a.id}, {b.id}, {c.id})")["holds"] is False
    assert check_relation(f, f"equal_dist({a.id}, {b.id}, {a.id}, {b.id})")["holds"] is True


def test_expressions_compose():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 3.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 4.0})
    # a chain of arithmetic
    assert evaluate(parse(f"dist({a.id}, {b.id}) + dist({a.id}, {c.id})"), f) == pytest.approx(7.0)
    # a comparison of two sums
    assert (
        evaluate(
            parse(
                f"dist({a.id}, {b.id}) + dist({a.id}, {c.id}) == "
                f"dist({b.id}, {a.id}) + dist({c.id}, {a.id})"
            ),
            f,
        )
        is True
    )


def test_and_or_compose_over_relations():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 3.0, "y": 0.0})
    c = f.call("pt_free", {"x": 0.0, "y": 4.0})
    expr = (
        f"dist({a.id}, {b.id}) == 3 and dist({a.id}, {c.id}) == 4"
    )
    assert check_relation(f, expr)["holds"] is True
    expr = f"dist({a.id}, {b.id}) == 9 or dist({a.id}, {c.id}) == 4"
    assert check_relation(f, expr)["holds"] is True
    expr = f"dist({a.id}, {b.id}) == 9 and dist({a.id}, {c.id}) == 4"
    assert check_relation(f, expr)["holds"] is False


def test_juxtaposition_is_rejected_with_a_helpful_message():
    f, _ids, _ = build_pentagon()
    with pytest.raises(ParseError) as exc:
        check_relation(f, "PA == 3")
    assert "dist" in str(exc.value).lower()


def test_check_relation_on_a_broken_expression_raises():
    f, _ids, _ = build_pentagon()
    with pytest.raises(ParseError):
        check_relation(f, "dist(A, B")


def test_check_relation_reports_the_wrong_kind_of_object():
    f, ids, _ = build_pentagon()
    ab = f.call("ln_two_points", {"a": ids["A"], "b": ids["B"]})
    with pytest.raises(GeometerError):
        check_relation(f, f"dist({ab.id}, {ids['A']})")


def test_a_relation_holding_is_reported_with_a_near_zero_residual():
    f, _ids, _ = build_pentagon()
    # the pentagon has radius 1, so its side is 2*sin(36 degrees)
    side = 2 * math.sin(math.radians(36))
    report = check_relation(f, f"dist(A, B) == {side!r}")
    assert report["holds"] is True
    assert abs(report["residual"]) < 1e-9
