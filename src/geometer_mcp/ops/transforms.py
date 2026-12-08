"""Transforms that map a figure object onto a new object of the same kind.

Every op here returns ``returns="source"``: the kind of the image is the kind
of the object it transforms.
"""

from __future__ import annotations

import math

from .. import geom
from ..errors import DegenerateError, NotSupportedError
from ..registry import op


def _xy(obj):
    st = obj.state
    if "x" not in st:
        raise DegenerateError(f"{obj.id} is not a point")
    return st["x"], st["y"]


def _rotate_point(p, centre, degrees):
    rad = math.radians(degrees)
    c, s = math.cos(rad), math.sin(rad)
    x, y = p[0] - centre[0], p[1] - centre[1]
    return (centre[0] + c * x - s * y, centre[1] + s * x + c * y)


def _transform_state(st, point_map, radius_factor=1.0, orientation=1):
    """Apply a point map to an object state, preserving its shape."""
    if "x" in st and "y" in st:
        x, y = point_map((st["x"], st["y"]))
        return {"x": x, "y": y}

    if "lines" in st:
        return {
            "lines": [
                {"a": point_map(tuple(line["a"])), "b": point_map(tuple(line["b"]))}
                for line in st["lines"]
            ]
        }

    if "pts" in st:
        return {"pts": [point_map(tuple(p)) for p in st["pts"]]}

    if "center" in st and "r" in st and "start" in st:
        centre = point_map(tuple(st["center"]))
        r = abs(radius_factor) * float(st["r"])
        start_point = geom.point_at_angle(tuple(st["center"]), st["r"], st["start"])
        end_point = geom.point_at_angle(tuple(st["center"]), st["r"], st["end"])
        start = geom.angle_of(point_map(start_point), centre)
        end = geom.angle_of(point_map(end_point), centre)
        if orientation < 0:
            start, end = end, start
        return {"center": centre, "r": r, "start": start, "end": end}

    if "center" in st and "r" in st:
        return {
            "center": point_map(tuple(st["center"])),
            "r": abs(radius_factor) * float(st["r"]),
        }

    if "a" in st and "b" in st:
        return {"a": point_map(tuple(st["a"])), "b": point_map(tuple(st["b"]))}

    raise NotSupportedError("this object kind cannot be transformed")


def _mirror_map(mirror):
    st = mirror.state
    if "x" in st and "y" in st:
        cx, cy = st["x"], st["y"]
        return lambda p: (2.0 * cx - p[0], 2.0 * cy - p[1])
    if "a" in st and "b" in st:
        a, b = tuple(st["a"]), tuple(st["b"])

        def reflect(p):
            foot = geom.project_point(p, a, b)
            return (2.0 * foot[0] - p[0], 2.0 * foot[1] - p[1])

        return reflect
    raise DegenerateError("the mirror must be a point or a line")


@op(
    "tf_reflect",
    family="tf",
    params=[("obj", "ref"), ("mirror", "ref")],
    returns="source",
    doc="Reflect an object across a point (half-turn) or a line.",
)
def tf_reflect(f, args):
    point_map = _mirror_map(args["mirror"])
    orientation = 1 if "x" in args["mirror"].state else -1
    return _transform_state(args["obj"].state, point_map, 1.0, orientation)


@op(
    "tf_rotate",
    family="tf",
    params=[("obj", "ref"), ("center", "ref"), ("angle", "number")],
    returns="source",
    doc="Rotate an object about a point by angle degrees counter-clockwise.",
)
def tf_rotate(f, args):
    centre = _xy(args["center"])
    angle = float(args["angle"])
    return _transform_state(
        args["obj"].state, lambda p: _rotate_point(p, centre, angle)
    )


@op(
    "tf_translate",
    family="tf",
    params=[("obj", "ref"), ("from", "ref"), ("to", "ref")],
    returns="source",
    doc="Translate an object by the vector from one point to another.",
)
def tf_translate(f, args):
    start = _xy(args["from"])
    end = _xy(args["to"])
    offset = (end[0] - start[0], end[1] - start[1])
    return _transform_state(
        args["obj"].state, lambda p: (p[0] + offset[0], p[1] + offset[1])
    )


@op(
    "tf_scale",
    family="tf",
    params=[("obj", "ref"), ("center", "ref"), ("ratio", "number")],
    returns="source",
    doc="Scale an object about a point by the given ratio.",
)
def tf_scale(f, args):
    centre = _xy(args["center"])
    ratio = float(args["ratio"])
    return _transform_state(
        args["obj"].state,
        lambda p: (
            centre[0] + ratio * (p[0] - centre[0]),
            centre[1] + ratio * (p[1] - centre[1]),
        ),
        abs(ratio),
    )


@op(
    "tf_spiral",
    family="tf",
    params=[
        ("obj", "ref"),
        ("center", "ref"),
        ("angle", "number"),
        ("ratio", "number"),
    ],
    returns="source",
    doc="Rotate by angle degrees and scale by ratio about a point.",
)
def tf_spiral(f, args):
    centre = _xy(args["center"])
    angle = float(args["angle"])
    ratio = float(args["ratio"])

    def point_map(p):
        rotated = _rotate_point(p, centre, angle)
        return (
            centre[0] + ratio * (rotated[0] - centre[0]),
            centre[1] + ratio * (rotated[1] - centre[1]),
        )

    return _transform_state(args["obj"].state, point_map, abs(ratio))


@op(
    "tf_invert",
    family="tf",
    params=[("obj", "ref"), ("circle", "ref")],
    returns="source",
    doc="Invert an object in a circle. Points, circles, arcs and lines through "
    "the inversion centre are supported; a line off the centre maps to a "
    "circle, which this operation reports as unsupported.",
)
def tf_invert(f, args):
    source = args["obj"]
    inversion = args["circle"].state
    centre = tuple(inversion["center"])
    radius = float(inversion["r"])
    st = source.state

    if "x" in st and "y" in st:
        x, y = geom.inverse_in_circle((st["x"], st["y"]), inversion)
        return {"x": x, "y": y}

    if "center" in st and "r" in st and "start" in st:
        try:
            image = geom.inverse_circle(st, centre, radius)
        except DegenerateError as exc:
            raise NotSupportedError("the image of this arc is a line") from exc
        start_point = geom.point_at_angle(tuple(st["center"]), st["r"], st["start"])
        end_point = geom.point_at_angle(tuple(st["center"]), st["r"], st["end"])
        start_image = geom.inverse_in_circle(start_point, inversion)
        end_image = geom.inverse_in_circle(end_point, inversion)
        image["start"] = geom.angle_of(end_image, tuple(image["center"]))
        image["end"] = geom.angle_of(start_image, tuple(image["center"]))
        return image

    if "center" in st and "r" in st:
        try:
            return geom.inverse_circle(st, centre, radius)
        except DegenerateError as exc:
            raise NotSupportedError("the image of this circle is a line") from exc

    if "a" in st and "b" in st:
        a, b = tuple(st["a"]), tuple(st["b"])
        scale = max(geom.dist(centre, a), geom.dist(centre, b), 1.0)
        if geom.dist_to_line(centre, a, b) > geom.EPS * scale:
            raise NotSupportedError(
                "the image of a line off the inversion centre is a circle"
            )
        return {
            "a": tuple(geom.inverse_in_circle(a, inversion)),
            "b": tuple(geom.inverse_in_circle(b, inversion)),
        }

    raise NotSupportedError("this object kind cannot be inverted")
