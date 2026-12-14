"""The spec's operation catalog must be complete and discoverable."""

from geometer_mcp.core import Figure
from geometer_mcp.mcp.server import GeometerServer
from geometer_mcp.registry import REGISTRY

# The 144 operations from the design spec, section 7.2.
EXPECTED = set(
    """
fig_new fig_load fig_save fig_export_json fig_list fig_delete fig_clear fig_label
fig_range fig_clone fig_undo fig_redo
pt_free pt_on_line pt_on_segment pt_on_ray pt_on_circle pt_on_arc pt_midpoint pt_centroid
pt_circumcenter pt_incenter pt_excenter pt_orthocenter pt_nine_point_center pt_foot
pt_division pt_arc_midpoint pt_tangency pt_fermat pt_harmonic_conjugate pt_inverse
pt_pole pt_random_on
ix_line_line ix_line_circle ix_circle_circle ix_line_conic ix_conic_conic
ln_two_points seg_two_points ray_two_points vec_two_points ln_parallel ln_perpendicular
ln_perp_bisector ln_angle_bisector ln_angle_bisector_ext ln_at_angle ln_tangent_at
ln_tangents_from ln_radical_axis ln_centers ln_common_tangents ln_polar
ci_center_point ci_center_radius ci_diameter ci_through3 ci_incircle ci_excircle
ci_nine_point arc_three_points arc_minor arc_major semicircle ci_apollonius ci_inverse
ci_tangent_two_lines
pg_points pg_regular pg_medial pg_orthic pg_intouch pg_excentral pg_pedal
pg_convex_hull pg_complementary
cn_ellipse cn_parabola cn_hyperbola cn_through5 cn_center cn_tangent_at cn_intersections
lo_locus_point lo_locus_line lo_envelope lo_function_graph lo_parametric
tf_reflect tf_rotate tf_translate tf_scale tf_spiral tf_invert
ms_distance ms_length ms_perimeter ms_angle ms_angle_lines ms_arc_measure ms_area
ms_sector_area ms_segment_area ms_radius ms_diameter ms_circumference ms_ratio
ms_cross_ratio ms_slope ms_coordinates ms_polar ms_power ms_signed_area
ms_point_line_distance ms_median ms_altitude ms_bisector ms_distance_point_circle
pr_collinear pr_concyclic pr_conic pr_parallel pr_perpendicular pr_equal_length
pr_equal_angle pr_similar pr_congruent pr_midpoint pr_on pr_tangent pr_concurrent
pr_harmonic pr_between pr_inside
cl_euler_line cl_simson_line cl_miquel_point cl_spiral_center
mc_define mc_apply mc_list mc_delete
""".split()  # noqa: SIM905 - one name per line is the readable form here
)

# Deliberate extras beyond the spec: convenience points, the internal move op,
# the relation-evaluator op, and the pre-rename semicircle spelling.
EXTRAS = {
    "arc_center_angles",
    "ms_arc_length",
    "pt_brocard",
    "check_relation",
    "ci_semicircle",
    "pt_gergonne",
    "pt_isodynamic",
    "pt_isogonal_conjugate",
    "pt_mittenpunkt",
    "pt_move",
    "pt_nagel",
    "pt_orthopole",
    "pt_radical_center",
    "pt_spieker",
    "pt_similitude_center",
    "pt_symmedian",
    "test_double",  # registered by tests/conftest.py
}


def test_the_expected_catalog_has_144_names():
    assert len(EXPECTED) == 144


def test_the_package_version_matches_the_release():
    import geometer_mcp

    assert geometer_mcp.__version__ == "0.2.0"


def test_every_expected_operation_is_registered():
    missing = EXPECTED - set(REGISTRY)
    assert not missing, f"missing operations: {sorted(missing)}"


def test_the_registry_is_the_catalog_plus_documented_extras():
    assert set(REGISTRY) == EXPECTED | EXTRAS


def test_every_catalog_operation_has_an_mcp_tool():
    tools = {tool["name"] for tool in GeometerServer().list_tools()}
    missing = EXPECTED - tools
    assert not missing, f"missing tools: {sorted(missing)}"


def test_ci_center_radius_builds_a_circle():
    f = Figure()
    centre = f.call("pt_free", {"x": 2.0, "y": 3.0})
    circle = f.call("ci_center_radius", {"center": centre, "r": 5.0})
    assert circle.state["center"] == (2.0, 3.0)
    assert circle.state["r"] == 5.0


def test_semicircle_is_the_documented_spelling():
    f = Figure()
    a = f.call("pt_free", {"x": -1.0, "y": 0.0})
    b = f.call("pt_free", {"x": 1.0, "y": 0.0})
    arc = f.call("semicircle", {"a": a, "b": b})
    assert arc.state["center"] == (0.0, 0.0)
    assert arc.state["r"] == 1.0


def test_figure_session_operations_work_in_place():
    f = Figure()
    p = f.call("pt_free", {"x": 1.0, "y": 2.0})
    f.call("fig_label", {"ref": p, "label": "A"})
    listing = f.call("fig_list", {})
    assert listing["objects"][0]["label"] == "A"

    exported = f.call("fig_export_json", {})
    assert exported["schema"] == 1

    clone = f.call("fig_clone", {})
    assert clone["schema"] == 1 and len(clone["objects"]) == 1

    f.call("fig_undo", {})
    assert f.objs[p.id].label is None

    f.call("fig_clear", {})
    assert f.objs == {}


def test_figure_save_and_load_in_place(tmp_path):
    f = Figure()
    f.call("pt_free", {"x": 1.0, "y": 2.0})
    path = tmp_path / "figure.json"
    f.call("fig_save", {"path": str(path)})

    g = Figure()
    g.call("fig_load", {"path": str(path)})
    assert len(g.objs) == 1

    g.call("fig_new", {})
    assert g.objs == {}
