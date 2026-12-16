"""Pure geometry helpers shared by the operation families.

Points are plain ``(x, y)`` tuples. Every function here is stateless.
"""

from __future__ import annotations

import math

from .errors import DegenerateError

EPS = 1e-12

# Degeneracy tests must be relative to the size of the figure: a triangle with
# side 1e-8 is just as legitimate as one with side 1e8.
REL_EPS = 1e-12


def _scale(*points):
    """The largest distance between the given points."""
    best = 0.0
    for i, p in enumerate(points):
        for q in points[i + 1 :]:
            best = max(best, math.hypot(p[0] - q[0], p[1] - q[1]))
    return best


def _collinear(a, b, c):
    """True when a, b, c are collinear (within a relative tolerance)."""
    area2 = abs(cross(sub(b, a), sub(c, a)))
    scale = _scale(a, b, c)
    return area2 <= REL_EPS * scale * scale


def collinear(a, b, c):
    """Public relative collinearity test."""
    return _collinear(a, b, c)


def require_triangle(a, b, c):
    """Reject a degenerate triangle (collinear or coincident vertices)."""
    if _scale(a, b, c) <= 0.0 or _collinear(a, b, c):
        raise DegenerateError("degenerate triangle")


# ---- vectors ------------------------------------------------------------


def add(p, q):
    return (p[0] + q[0], p[1] + q[1])


def sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def scale(p, k):
    return (p[0] * k, p[1] * k)


def dot(p, q):
    return p[0] * q[0] + p[1] * q[1]


def cross(p, q):
    return p[0] * q[1] - p[1] * q[0]


def norm(p):
    return math.hypot(p[0], p[1])


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def unit(p):
    n = norm(p)
    if n <= EPS:
        raise DegenerateError("zero-length vector")
    return (p[0] / n, p[1] / n)


def perp(p):
    """Rotate 90 degrees counterclockwise."""
    return (-p[1], p[0])


def lerp(p, q, t):
    return (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))


# ---- angles -------------------------------------------------------------


def angle_of(p, center=(0.0, 0.0)):
    """Angle of p around center, in degrees, measured counterclockwise from +x."""
    return math.degrees(math.atan2(p[1] - center[1], p[0] - center[0]))


def point_at_angle(center, r, degrees):
    rad = math.radians(degrees)
    return (center[0] + r * math.cos(rad), center[1] + r * math.sin(rad))


def arc_state(center, r, start, end, ccw=True):
    """A normalised arc state.

    The stored ``end`` always lies on the requested side of ``start``: for a
    counter-clockwise arc it is ``start + sweep`` (so an arc from 350 to 10
    stores end 370, not 10). This keeps interpolation, measurement and
    rendering agreeing across the 0-degree seam.
    """
    if r <= EPS:
        raise DegenerateError("arc of zero radius")
    start = float(start)
    end = float(end)
    if end != start:
        if ccw:
            end = start + (end - start) % 360.0
        else:
            end = start - (start - end) % 360.0
    return {
        "center": (center[0], center[1]),
        "r": float(r),
        "start": start,
        "end": end,
        "ccw": bool(ccw),
    }


def ccw_sweep(start_deg, end_deg):
    """Counterclockwise sweep from start to end, in (0, 360]."""
    sweep = (end_deg - start_deg) % 360.0
    return sweep if sweep > EPS else 360.0


def arc_sweep_deg(arc):
    """Magnitude of an arc's sweep honoring its ``ccw`` flag.

    A zero sweep is treated as a full turn (360 degrees), matching the
    renderer's convention for a full-circle arc.
    """
    start = float(arc["start"])
    end = float(arc["end"])
    ccw = bool(arc.get("ccw", True))
    sweep = (end - start) % 360.0 if ccw else (start - end) % 360.0
    return sweep if sweep > EPS else 360.0


def arc_from_start_sweep(center, r, start_deg, sweep_deg, ccw=True):
    """Build a canonical arc state from a start angle and a sweep magnitude.

    Unlike :func:`arc_state` this keeps a full 360-degree sweep as
    ``start + 360`` (or ``start - 360`` for clockwise arcs) so that measure,
    interpolation and rendering agree for full-circle arcs.
    """
    sweep = float(sweep_deg)
    start = float(start_deg)
    end = start + sweep if ccw else start - sweep
    return {
        "center": (center[0], center[1]),
        "r": float(r),
        "start": start,
        "end": end,
        "ccw": bool(ccw),
    }


def arc_point(arc, fraction: float):
    """The point at ``fraction`` (0..1) along an arc, honoring ``ccw``."""
    sweep = arc_sweep_deg(arc)
    start = float(arc["start"])
    direction = 1.0 if arc.get("ccw", True) else -1.0
    angle = start + direction * float(fraction) * sweep
    return point_at_angle(arc["center"], arc["r"], angle)


def arc_contains_angle(arc, degrees: float, angular_tol: float = 1e-9) -> bool:
    """Whether an angle (measured around the centre) lies on the arc."""
    start = float(arc["start"])
    ccw = bool(arc.get("ccw", True))
    sweep = arc_sweep_deg(arc)
    if sweep >= 360.0 - angular_tol:
        return True
    raw = (degrees - start) % 360.0 if ccw else (start - degrees) % 360.0
    if raw >= 360.0 - angular_tol:
        raw = 0.0
    return raw <= sweep + angular_tol


def point_on_arc(p, arc, angular_tol: float = 1e-9) -> float:
    """Distance-like deviation of a point from an arc (zero when on it)."""
    center = tuple(arc["center"])
    r = float(arc["r"])
    radial = abs(dist(p, center) - r)
    if arc_contains_angle(arc, angle_of(p, center), angular_tol):
        return radial
    start_pt = point_at_angle(center, r, arc["start"])
    end_pt = point_at_angle(center, r, arc["end"])
    gap = min(dist(p, start_pt), dist(p, end_pt))
    return max(radial, gap)


# ---- lines --------------------------------------------------------------


def line_through(p, q):
    """Return (a, b, c) for the line a*x + b*y + c = 0 through p and q."""
    if dist(p, q) <= REL_EPS * max(1.0, _scale(p, q)):
        raise DegenerateError("coincident points define no line")
    a = p[1] - q[1]
    b = q[0] - p[0]
    if abs(a) <= EPS and abs(b) <= EPS:
        raise DegenerateError("coincident points define no line")
    c = -(a * p[0] + b * p[1])
    return (a, b, c)


def line_direction(p, q):
    return sub(q, p)


def project_point(p, a, b):
    """Orthogonal projection of p onto the line through a and b."""
    d = sub(b, a)
    n = norm(d)
    if n <= REL_EPS * max(1.0, n):
        raise DegenerateError("coincident points define no line")
    denom = dot(d, d)
    t = dot(sub(p, a), d) / denom
    return lerp(a, b, t)


def intersect_lines(l1, l2):
    """l1, l2 are (a, b, c) triples; returns the intersection point."""
    a1, b1, c1 = l1
    a2, b2, c2 = l2
    n1 = math.hypot(a1, b1)
    n2 = math.hypot(a2, b2)
    if n1 <= EPS or n2 <= EPS:
        raise DegenerateError("degenerate line")
    det = a1 * b2 - a2 * b1
    if abs(det) <= REL_EPS * n1 * n2:
        raise DegenerateError("parallel or coincident lines")
    return ((b1 * c2 - b2 * c1) / det, (a2 * c1 - a1 * c2) / det)


# ---- circles ------------------------------------------------------------


def circle_from_center(center, through):
    r = dist(center, through)
    if r <= EPS:
        raise DegenerateError("circle of zero radius")
    return {"center": (center[0], center[1]), "r": r}


def circumcenter(a, b, c):
    """Centre of the circle through three points."""
    if _collinear(a, b, c):
        raise DegenerateError("collinear points have no circumcircle")
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if d == 0.0:
        raise DegenerateError("collinear points have no circumcircle")
    a2 = a[0] ** 2 + a[1] ** 2
    b2 = b[0] ** 2 + b[1] ** 2
    c2 = c[0] ** 2 + c[1] ** 2
    ux = (a2 * (b[1] - c[1]) + b2 * (c[1] - a[1]) + c2 * (a[1] - b[1])) / d
    uy = (a2 * (c[0] - b[0]) + b2 * (a[0] - c[0]) + c2 * (b[0] - a[0])) / d
    return (ux, uy)


def sides(a, b, c):
    """Side lengths opposite A, B, C."""
    return dist(b, c), dist(c, a), dist(a, b)


def barycentric(a, b, c, weights):
    """Weighted average of three points with the given barycentric weights."""
    wa, wb, wc = weights
    total = wa + wb + wc
    if abs(total) <= EPS:
        raise DegenerateError("degenerate barycentric weights")
    return (
        (wa * a[0] + wb * b[0] + wc * c[0]) / total,
        (wa * a[1] + wb * b[1] + wc * c[1]) / total,
    )


def barycentric_coords(p, a, b, c):
    """Barycentric coordinates of p with respect to triangle abc."""
    total = cross(sub(b, a), sub(c, a))
    scale = _scale(a, b, c)
    if scale <= 0.0 or abs(total) <= REL_EPS * scale * scale:
        raise DegenerateError("degenerate triangle")
    wa = cross(sub(b, p), sub(c, p)) / total
    wb = cross(sub(c, p), sub(a, p)) / total
    wc = cross(sub(a, p), sub(b, p)) / total
    return wa, wb, wc


def incenter(a, b, c):
    require_triangle(a, b, c)
    la, lb, lc = sides(a, b, c)
    return barycentric(a, b, c, (la, lb, lc))


def excenter(a, b, c, which="A"):
    require_triangle(a, b, c)
    la, lb, lc = sides(a, b, c)
    if which == "A":
        w = (-la, lb, lc)
    elif which == "B":
        w = (la, -lb, lc)
    elif which == "C":
        w = (la, lb, -lc)
    else:
        raise DegenerateError(f"unknown excenter {which!r}")
    return barycentric(a, b, c, w)


def centroid(a, b, c):
    return barycentric(a, b, c, (1.0, 1.0, 1.0))


def orthocenter(a, b, c):
    o = circumcenter(a, b, c)
    # H = A + B + C - 2*O
    return (
        a[0] + b[0] + c[0] - 2 * o[0],
        a[1] + b[1] + c[1] - 2 * o[1],
    )


def nine_point_center(a, b, c):
    o = circumcenter(a, b, c)
    h = orthocenter(a, b, c)
    return ((o[0] + h[0]) / 2, (o[1] + h[1]) / 2)


def triangle_angles(a, b, c):
    """Interior angles in degrees at A, B, C."""

    def angle_at(p, q, r):
        u = sub(q, p)
        v = sub(r, p)
        nu, nv = norm(u), norm(v)
        if nu <= EPS or nv <= EPS:
            raise DegenerateError("degenerate triangle")
        cosang = max(-1.0, min(1.0, dot(u, v) / (nu * nv)))
        return math.degrees(math.acos(cosang))

    return (angle_at(a, b, c), angle_at(b, a, c), angle_at(c, a, b))


def equilateral_apex(p, q, sign):
    """Third vertex of the equilateral triangle on pq, on the given side.

    ``sign`` selects the side: the apex lies on the left of p->q when sign > 0.
    """
    m = lerp(p, q, 0.5)
    side = scale(perp(unit(sub(q, p))), math.sqrt(3) / 2 * dist(p, q))
    return add(m, scale(side, sign))


def fermat(a, b, c, which=1):
    """Fermat (Torricelli) point: the three vertices subtend 120 degrees.

    ``which=1`` gives the first Fermat point, ``which=2`` the second.
    """
    if which not in (1, 2):
        raise DegenerateError("which must be 1 (first Fermat point) or 2 (second)")
    require_triangle(a, b, c)
    angles = triangle_angles(a, b, c)
    if max(angles) >= 120.0 - 1e-9:
        # the Fermat point collapses onto the obtuse vertex
        idx = max(range(3), key=lambda i: angles[i])
        return (a, b, c)[idx]

    def apex(p, q, third):
        """Equilateral apex on pq, on the side opposite third (first Fermat
        point) or the same side (second Fermat point)."""
        left = cross(sub(q, p), sub(third, p))
        # +1 places the apex to the left of p->q, since perp() rotates CCW
        sign = -1.0 if left > 0 else 1.0
        if which == 2:
            sign = -sign
        return equilateral_apex(p, q, sign)

    apex_bc = apex(b, c, a)
    apex_ca = apex(c, a, b)
    return intersect_lines(line_through(a, apex_bc), line_through(b, apex_ca))


def isogonal_conjugate(a, b, c, p):
    """The isogonal conjugate of p with respect to triangle abc."""
    la, lb, lc = sides(a, b, c)
    x, y, z = barycentric_coords(p, a, b, c)
    if min(abs(x), abs(y), abs(z)) <= EPS:
        raise DegenerateError(
            "point lies on a sideline; its isogonal conjugate is at infinity"
        )
    return barycentric(a, b, c, (la * la / x, lb * lb / y, lc * lc / z))


def harmonic_conjugate(a, b, c):
    """Point d on line abc with cross ratio (a, b; c, d) = -1."""
    d = sub(b, a)
    n = norm(d)
    if n <= REL_EPS * max(1.0, n):
        raise DegenerateError("coincident points define no line")
    t_c = dot(sub(c, a), d) / dot(d, d)
    denom = 2 * t_c - 1
    if abs(denom) <= EPS:
        raise DegenerateError("harmonic conjugate is at infinity")
    return lerp(a, b, t_c / denom)


def inverse_in_circle(p, circle):
    center, r = circle["center"], circle["r"]
    v = sub(p, center)
    d = norm(v)
    if d <= REL_EPS * max(float(r), 1e-300):
        raise DegenerateError("point is the centre of inversion")
    d2 = dot(v, v)
    return add(center, scale(v, r * r / d2))


def pole_of_line(circle, a, b):
    """Pole of the line ab with respect to a circle."""
    center, r = circle["center"], circle["r"]
    n = perp(unit(sub(b, a)))
    denom = dot(n, sub(a, center))
    if abs(denom) <= REL_EPS * max(float(r), 1e-300):
        raise DegenerateError("line through the centre has no finite pole")
    lam = (r * r) / denom
    return add(center, scale(n, lam))


def tangent_point(p, circle, which=0):
    """Point where a tangent from p touches the circle."""
    if which not in (0, 1):
        raise DegenerateError("which must be 0 or 1")
    center, r = circle["center"], circle["r"]
    v = sub(p, center)
    d = norm(v)
    if d <= r + REL_EPS * max(float(r), 1.0):
        raise DegenerateError("point is not outside the circle")
    alpha = angle_of(p, center)
    theta = math.degrees(math.acos(r / d))
    sign = 1.0 if which == 0 else -1.0
    return point_at_angle(center, r, alpha + sign * theta)


def angle_bisector_point(a, b, c):
    """Point on the internal bisector of angle abc, at unit distance from b."""
    u = unit(sub(a, b))
    v = unit(sub(c, b))
    w = unit(add(u, v))
    return add(b, w)


def circle_line_intersections(circle, a, b):
    """Intersections of the circle with the line through a and b."""
    center, r = circle["center"], circle["r"]
    d = unit(sub(b, a))
    v = sub(center, a)
    proj = dot(v, d)
    perp2 = dot(v, v) - proj * proj
    disc = r * r - perp2
    tol = REL_EPS * max(r * r, 1e-300)
    if disc < -tol:
        raise DegenerateError("line misses the circle")
    disc = max(disc, 0.0)
    h = math.sqrt(disc)
    base = add(a, scale(d, proj))
    if disc <= tol:
        return [base]
    p1 = add(base, scale(d, h))
    p2 = add(base, scale(d, -h))
    return sorted([p1, p2], key=lambda p: (p[0], p[1]))


def circle_circle_intersections(c1, c2):
    """Intersections of two circles, ordered by increasing x then y."""
    p0, p1 = c1["center"], c2["center"]
    r0, r1 = c1["r"], c2["r"]
    d = dist(p0, p1)
    size = max(r0, r1, d, 1e-300)
    tol = REL_EPS * size
    if d <= tol:
        raise DegenerateError("concentric circles have no unique intersection")
    if d > r0 + r1 + tol or d < abs(r0 - r1) - tol:
        raise DegenerateError("the circles do not meet")

    u = unit(sub(p1, p0))
    a = (r0 * r0 - r1 * r1 + d * d) / (2 * d)
    h2 = r0 * r0 - a * a
    tol2 = REL_EPS * size * size
    if h2 < -tol2:
        raise DegenerateError("the circles do not meet")
    h = math.sqrt(max(h2, 0.0))
    base = add(p0, scale(u, a))
    if h <= tol:
        # externally or internally tangent: a single point
        return [base]
    n = perp(u)
    return sorted([add(base, scale(n, h)), add(base, scale(n, -h))], key=lambda p: (p[0], p[1]))


def parallel_line_through(p, a, b):
    """The line through p parallel to the line ab."""
    d = sub(b, a)
    n = norm(d)
    if n <= EPS:
        raise DegenerateError("coincident points define no line")
    u = scale(d, 1.0 / n)
    return {"a": p, "b": add(p, u)}


def perpendicular_line_through(p, a, b):
    """The line through p perpendicular to the line ab."""
    d = sub(b, a)
    n = norm(d)
    if n <= EPS:
        raise DegenerateError("coincident points define no line")
    u = scale(perp(scale(d, 1.0 / n)), 1.0)
    return {"a": p, "b": add(p, u)}


def perpendicular_bisector(a, b):
    """The perpendicular bisector of segment ab."""
    m = lerp(a, b, 0.5)
    d = sub(b, a)
    n = norm(d)
    if n <= EPS:
        raise DegenerateError("coincident points define no line")
    u = scale(perp(scale(d, 1.0 / n)), 1.0)
    return {"a": m, "b": add(m, u)}


def angle_bisector_lines(vertex, a, c, external=False):
    """The internal (or external) angle bisector at vertex between a and c."""
    u = unit(sub(a, vertex))
    v = unit(sub(c, vertex))
    w = add(u, v)
    if norm(w) <= EPS:
        raise DegenerateError("the two sides are opposite rays")
    w = unit(w)
    if external:
        w = perp(w)
    return {"a": vertex, "b": add(vertex, w)}


def line_at_angle(p, degrees):
    """The line through p making the given angle with the positive x-axis."""
    rad = math.radians(degrees)
    u = (math.cos(rad), math.sin(rad))
    return {"a": p, "b": add(p, u)}


def tangent_at(circle, point):
    """The tangent line to a circle at a point on it."""
    center, r = circle["center"], circle["r"]
    v = sub(point, center)
    if abs(norm(v) - r) > 1e-7 * max(r, 1.0):
        raise DegenerateError("the point is not on the circle")
    if norm(v) <= REL_EPS * max(float(r), 1e-300):
        raise DegenerateError("cannot take a tangent at the centre")
    u = unit(v)
    return {"a": point, "b": add(point, perp(u))}


def tangents_from_point(p, circle):
    """The two tangents from an external point to a circle."""
    center, r = circle["center"], circle["r"]
    d = dist(p, center)
    if d <= r + REL_EPS * max(float(r), 1.0):
        raise DegenerateError("the point is not outside the circle")
    alpha = angle_of(p, center)
    theta = math.degrees(math.acos(r / d))
    out = []
    for sign in (1.0, -1.0):
        t = point_at_angle(center, r, alpha + sign * theta)
        out.append({"a": p, "b": t})
    return out


def radical_axis(c1, c2):
    """The line of equal power with respect to two circles.

    Equal power means ``|x-p0|^2 - r0^2 = |x-p1|^2 - r1^2``, which expands to
    ``x . (p1 - p0) = k`` with ``k = (|p1|^2 - |p0|^2 + r0^2 - r1^2) / 2``.
    """
    p0, r0 = c1["center"], c1["r"]
    p1, r1 = c2["center"], c2["r"]
    n = sub(p1, p0)
    if norm(n) <= REL_EPS * max(float(r0), float(r1), 1e-300):
        raise DegenerateError("concentric circles have no radical axis")
    k = (dot(p1, p1) - dot(p0, p0) + r0 * r0 - r1 * r1) / 2.0
    u = scale(n, 1.0 / norm(n))
    # the foot of the perpendicular from p0 onto the line x.n = k
    t = (k - dot(p0, n)) / norm(n)
    foot = add(p0, scale(u, t))
    return {"a": foot, "b": add(foot, perp(u))}


def radical_center(c1, c2, c3):
    """The radical centre of three circles: the common point of equal power."""
    first = radical_axis(c1, c2)
    second = radical_axis(c1, c3)
    return intersect_lines(
        line_through(first["a"], first["b"]),
        line_through(second["a"], second["b"]),
    )


def common_tangents(c1, c2):
    """The common tangents of two disjoint circles.

    External tangents touch both circles on the same side; internal tangents
    cross between them.
    """
    p0, r0 = c1["center"], c1["r"]
    p1, r1 = c2["center"], c2["r"]
    d = dist(p0, p1)
    size = max(r0, r1, d, 1e-300)
    tol = REL_EPS * size
    if d <= tol:
        raise DegenerateError("concentric circles have no common tangents")
    if d < abs(r0 - r1) - tol:
        raise DegenerateError("one circle contains the other")
    u = unit(sub(p1, p0))
    n = perp(u)

    out = []
    for same_side in (True, False):
        # for external tangents the signed radii agree; for internal they differ
        diff = (r0 - r1) if same_side else (r0 + r1)
        h2 = d * d - diff * diff
        if h2 <= tol * tol:
            continue
        h = math.sqrt(h2)
        # the tangent line's normal, in the frame (u, perp(u))
        normal = add(scale(u, diff / d), scale(n, h / d))
        s2 = 1.0 if same_side else -1.0
        t0 = add(p0, scale(normal, r0))
        t1 = add(p1, scale(normal, s2 * r1))
        out.append({"a": t0, "b": t1})
        # the mirror image of this tangent, on the other side of the line of centres
        mirror = add(scale(u, diff / d), scale(n, -h / d))
        t0m = add(p0, scale(mirror, r0))
        t1m = add(p1, scale(mirror, s2 * r1))
        out.append({"a": t0m, "b": t1m})
    return out


def polar_of_point(circle, p):
    """The polar line of a point with respect to a circle."""
    center, r = circle["center"], circle["r"]
    v = sub(p, center)
    if norm(v) <= EPS:
        raise DegenerateError("the polar of the centre is at infinity")
    u = unit(v)
    k = r * r / norm(v)
    foot = add(center, scale(u, k))
    return {"a": foot, "b": add(foot, perp(u))}


def apollonius_circle(a, b, ratio):
    """The circle of points P with PA / PB = ratio.

    The centre lies on AB and divides it externally in the ratio ratio^2; the
    radius is d * ratio / |ratio^2 - 1|.
    """
    if ratio <= 0:
        raise DegenerateError("the ratio must be positive")
    d = dist(a, b)
    if d <= EPS:
        raise DegenerateError("the two points coincide")
    if abs(ratio - 1.0) <= EPS:
        raise DegenerateError("for ratio 1 the locus is the perpendicular bisector")
    u = unit(sub(b, a))
    centre = add(a, scale(u, d * ratio * ratio / (ratio * ratio - 1.0)))
    r = abs(d * ratio / (ratio * ratio - 1.0))
    return {"center": centre, "r": r}


def inverse_circle(circle, center, r):
    """The circle that is the inverse of the given circle under inversion in
    the circle of centre and radius r.

    For a circle of centre c and radius R at distance d from the inversion
    centre, the image has centre at ``r^2 c / (d^2 - R^2)`` and radius
    ``r^2 R / |d^2 - R^2|``. When ``d = R`` the image is a line.
    """
    v = sub(circle["center"], center)
    d2 = dot(v, v)
    radius = circle["r"]
    denom = d2 - radius * radius
    if abs(denom) <= EPS:
        raise DegenerateError("the circle passes through the inversion centre")
    factor = r * r / denom
    return {"center": add(center, scale(v, factor)), "r": r * r * radius / abs(denom)}


def circle_tangent_to_two_lines(l1, l2, through):
    """A circle tangent to both lines and passing through the given point.

    The centre lies on one of the two angle bisectors at the intersection of
    the lines, and the radius is its distance to either line.
    """
    A1, B1, C1 = line_through(l1["a"], l1["b"])
    A2, B2, C2 = line_through(l2["a"], l2["b"])
    n1 = math.hypot(A1, B1)
    n2 = math.hypot(A2, B2)
    det = A1 * B2 - A2 * B1
    if abs(det) <= REL_EPS * n1 * n2:
        raise DegenerateError("the lines are parallel")
    vertex = (
        (B1 * C2 - B2 * C1) / det,
        (A2 * C1 - A1 * C2) / det,
    )

    u1 = (A1 / n1, B1 / n1)
    u2 = (A2 / n2, B2 / n2)
    c1 = C1 / n1

    best = None
    for sign in (1.0, -1.0):
        w = (u1[0] + sign * u2[0], u1[1] + sign * u2[1])
        wn = math.hypot(*w)
        if wn <= EPS:
            continue
        w = (w[0] / wn, w[1] / wn)

        # centre = vertex + t*w; radius = |signed distance to line 1| = |t * (u1 . w)|
        # and the circle passes through `through`: |centre - through| = radius
        vx = vertex[0] - through[0]
        vy = vertex[1] - through[1]
        proj = u1[0] * w[0] + u1[1] * w[1]
        aa = 1.0 - proj * proj
        bb = 2.0 * (vx * w[0] + vy * w[1])
        cc = vx * vx + vy * vy

        roots = []
        if abs(aa) <= EPS:
            if abs(bb) > EPS:
                roots.append(-cc / bb)
        else:
            disc = bb * bb - 4 * aa * cc
            if disc >= -EPS:
                sq = math.sqrt(max(disc, 0.0))
                roots = [(-bb + sq) / (2 * aa), (-bb - sq) / (2 * aa)]

        for t in roots:
            centre = add(vertex, scale(w, t))
            r = abs(centre[0] * u1[0] + centre[1] * u1[1] + c1)
            if r <= EPS:
                continue
            if abs(dist(centre, through) - r) <= 1e-7 * max(r, 1.0) and (
                best is None or r < best[1]
            ):
                best = (centre, r)

    if best is None:
        raise DegenerateError("no circle tangent to both lines passes through the point")
    return {"center": best[0], "r": best[1]}


def incircle(a, b, c):
    centre = incenter(a, b, c)
    r = dist_to_line(centre, a, b)
    if r <= EPS:
        raise DegenerateError("degenerate triangle")
    return {"center": centre, "r": r}


def excircle(a, b, c, which="A"):
    centre = excenter(a, b, c, which)
    r = dist_to_line(centre, a, b)
    if r <= EPS:
        raise DegenerateError("degenerate triangle")
    return {"center": centre, "r": r}


def dist_to_line(p, u, v):
    d = sub(v, u)
    n = norm(d)
    if n <= EPS:
        raise DegenerateError("coincident points define no line")
    return abs(cross(d, sub(p, u))) / n


def nine_point_circle(a, b, c):
    """The nine-point circle: centre at the midpoint of O and H, radius R/2."""
    centre = nine_point_center(a, b, c)
    o = circumcenter(a, b, c)
    return {"center": centre, "r": dist(o, a) / 2.0}



def orthopole(a, b, c, p, q):
    """The orthopole of the line through p and q for triangle abc.

    Drop perpendiculars from a, b, c to line pq, giving feet d, e, f. The lines
    through d, e, f perpendicular to bc, ca, ab respectively are concurrent;
    their common point is the orthopole.
    """

    if norm(sub(q, p)) <= EPS:
        raise DegenerateError("coincident points define no line")

    def perpendicular_through(point, u, v):
        dx, dy = sub(v, u)
        return line_through(point, add(point, (-dy, dx)))

    d = project_point(a, p, q)
    e = project_point(b, p, q)
    first = perpendicular_through(d, b, c)
    second = perpendicular_through(e, c, a)
    return intersect_lines(first, second)
