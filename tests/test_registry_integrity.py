"""Registry integrity and end-to-end stress tests.

Every registered operation must be reachable, well documented, and produce a
usable state — and the relation language must work across every family.
"""

import pytest

from geometer_mcp.core import Figure
from geometer_mcp.errors import ParseError
from geometer_mcp.registry import REGISTRY

FAMILIES = {
    "pt",
    "ix",
    "ln",
    "ci",
    "pg",
    "ms",
    "pr",
    "rel",
    "fig",
    "cl",
    "mc",
    "cn",
    "lo",
    "tf",
    "test",  # the test-only operation registered in conftest.py
}

# The catalog groups some object kinds together: arcs live with circles,
# segments/rays/vectors with lines, and the relation tools are meta tools.
FAMILY_PREFIXES = {
    "ci": ("ci_", "arc_", "semi"),
    "ln": ("ln_", "seg_", "ray_", "vec_"),
    "rel": ("check_relation",),
}


def test_the_registry_is_not_empty():
    assert len(REGISTRY) > 50


def test_every_operation_has_a_docstring():
    for name, spec in REGISTRY.items():
        assert spec.doc, f"{name} has no documentation"
        assert spec.doc.strip(), f"{name} has empty documentation"


def test_every_operation_has_a_family():
    for name, spec in REGISTRY.items():
        assert spec.family, f"{name} has no family"


def test_every_operation_name_is_unique_and_prefixed_by_its_family():
    for name, spec in REGISTRY.items():
        prefixes = FAMILY_PREFIXES.get(spec.family, (spec.family + "_",))
        assert name.startswith(prefixes), f"{name} does not match family {spec.family}"


def test_every_family_is_known():
    for name, spec in REGISTRY.items():
        assert spec.family in FAMILIES, f"{name} has unknown family {spec.family}"


def test_every_parameter_has_a_known_type():
    known = {"ref", "number", "integer", "string", "boolean", "pointlist", "array", "object"}
    for name, spec in REGISTRY.items():
        for pname, ptype in spec.params:
            assert ptype in known, f"{name}.{pname} has unknown type {ptype}"


def test_every_parameter_name_is_a_plain_identifier():
    for name, spec in REGISTRY.items():
        for pname, _ in spec.params:
            assert pname.isidentifier(), f"{name}.{pname} is not an identifier"


def test_defaults_only_name_real_parameters():
    for name, spec in REGISTRY.items():
        declared = {p for p, _ in spec.params}
        for key in spec.defaults:
            assert key in declared, f"{name} has a default for undeclared {key}"


def test_operations_returning_points_have_point_shaped_states():
    """A 'point' op must produce x and y."""
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 3.0}).id
    for name, spec in REGISTRY.items():
        if spec.returns != "point" or spec.action:
            continue
        # only test the ones we know how to feed
        feed = {
            "pt_midpoint": {"a": a, "b": b},
            "pt_centroid": {"a": a, "b": b, "c": c},
            "pt_circumcenter": {"a": a, "b": b, "c": c},
            "pt_incenter": {"a": a, "b": b, "c": c},
            "pt_orthocenter": {"a": a, "b": b, "c": c},
            "pt_nine_point_center": {"a": a, "b": b, "c": c},
            "pt_nagel": {"a": a, "b": b, "c": c},
            "pt_gergonne": {"a": a, "b": b, "c": c},
            "pt_spieker": {"a": a, "b": b, "c": c},
            "pt_symmedian": {"a": a, "b": b, "c": c},
            "pt_mittenpunkt": {"a": a, "b": b, "c": c},
            "pt_fermat": {"a": a, "b": b, "c": c},
            "pt_excenter": {"a": a, "b": b, "c": c},
        }
        if name in feed:
            obj = f.call(name, feed[name])
            assert "x" in obj.state, f"{name} produced no x"
            assert "y" in obj.state, f"{name} produced no y"


def test_measurements_always_report_a_numeric_value():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 3.0}).id
    d = f.call("pt_free", {"x": 1.0, "y": 1.0}).id
    for name, spec in REGISTRY.items():
        if spec.returns != "measurement":
            continue
        feed = {
            "ms_distance": {"a": a, "b": b},
            "ms_angle": {"a": a, "b": b, "c": c},
            "ms_ratio": {"a": a, "b": b, "c": a, "d": c},
            "ms_cross_ratio": {"a": a, "b": b, "c": c, "d": d},
            "ms_sector_area": {"r": 1.0, "angle": 90.0},
        }
        if name in feed:
            obj = f.call(name, feed[name])
            assert isinstance(obj.state["value"], float), name


def test_predicates_always_report_holds_and_margin():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    b = f.call("pt_free", {"x": 4.0, "y": 0.0}).id
    c = f.call("pt_free", {"x": 0.0, "y": 3.0}).id
    d = f.call("pt_free", {"x": 1.0, "y": 1.0}).id
    for name, spec in REGISTRY.items():
        if spec.returns != "predicate":
            continue
        feed = {
            "pr_collinear": {"a": a, "b": b, "c": c},
            "pr_concyclic": {"a": a, "b": b, "c": c, "d": d},
            "pr_equal_length": {"a": a, "b": b, "c": a, "d": b},
            "pr_equal_angle": {"a": a, "b": b, "c": c, "a2": a, "b2": b, "c2": c},
            "pr_similar": {"a": a, "b": b, "c": c, "a2": a, "b2": b, "c2": c},
            "pr_congruent": {"a": a, "b": b, "c": c, "a2": a, "b2": b, "c2": c},
            "pr_midpoint": {"m": a, "a": a, "b": b},
            "pr_between": {"p": a, "a": a, "b": b},
            "pr_conic": {"a": a, "b": b, "c": c, "d": d},
            "pr_harmonic": {"a": a, "b": b, "c": c, "d": d},
        }
        if name in feed:
            obj = f.call(name, feed[name])
            assert isinstance(obj.state["holds"], bool), name
            assert isinstance(obj.state["margin"], float), name


def test_a_large_figure_can_be_built_and_saved():
    """The engine must hold a big construction without trouble."""
    f = Figure()
    centre = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    vertex = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": centre, "through": vertex}).id
    for i in range(40):
        angle = 9.0 * i + 3.0  # never collides with the vertex at angle 0
        p = f.call("pt_on_circle", {"circle": circle, "angle": angle}).id
        f.call("pt_midpoint", {"a": centre, "b": p})
    assert len(f.objs) > 80
    data = f.to_json()
    g = Figure.from_json(data)
    assert g.list_objects() == f.list_objects()


def test_a_figure_with_many_objects_recomputes_quickly():
    import time

    f = Figure()
    centre = f.call("pt_free", {"x": 0.0, "y": 0.0}).id
    vertex = f.call("pt_free", {"x": 1.0, "y": 0.0}).id
    circle = f.call("ci_center_point", {"center": centre, "through": vertex}).id
    for i in range(30):
        angle = 12.0 * i + 5.0
        p = f.call("pt_on_circle", {"circle": circle, "angle": angle}).id
        f.call("pt_circumcenter", {"a": centre, "b": p, "c": vertex})
    start = time.perf_counter()
    f.set_params(centre, {"x": 0.1, "y": 0.1})
    elapsed = time.perf_counter() - start
    assert elapsed < 2.0, f"recompute took {elapsed:.2f}s"


def test_the_relation_language_covers_every_family():
    """Every documented relation function and predicate parses at its arity."""
    from geometer_mcp.rel.parse import (
        ALL_FUNCTIONS,
        FUNCTIONS,
        PREDICATES,
        parse,
    )

    assert set(FUNCTIONS) == {"dist", "ang", "ratio", "area", "x", "y"}
    assert set(PREDICATES) == {
        "collinear",
        "concyclic",
        "parallel",
        "perp",
        "equal_dist",
        "midpoint",
        "on",
        "similar",
        "congruent",
    }
    assert set(ALL_FUNCTIONS) == set(FUNCTIONS) | set(PREDICATES)
    for name, arity in sorted(ALL_FUNCTIONS.items()):
        args = ", ".join(["1"] * arity)
        assert parse(f"{name}({args})").kind == "call", name
        # one argument too few or too many must be rejected
        with pytest.raises(ParseError):
            parse(f"{name}({', '.join(['1'] * (arity - 1))})")
        with pytest.raises(ParseError):
            parse(f"{name}({', '.join(['1'] * (arity + 1))})")


def test_a_figure_survives_a_json_round_trip_with_a_relation_in_it():
    f = Figure()
    a = f.call("pt_free", {"x": 0.0, "y": 0.0})
    b = f.call("pt_free", {"x": 4.0, "y": 0.0})
    f.set_label(a.id, "A")
    f.set_label(b.id, "B")
    f.call("check_relation", {"expr": "dist(A, B) == 4"})

    g = Figure.from_json(f.to_json())
    assert g.list_objects() == f.list_objects()
