"""Pure geometry helpers shared by the operation families.

Points are plain ``(x, y)`` tuples. Every function here is stateless.
"""

from __future__ import annotations

import math

from .errors import DegenerateError

EPS = 1e-12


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


def ccw_sweep(start_deg, end_deg):
    """Counterclockwise sweep from start to end, in (0, 360]."""
    sweep = (end_deg - start_deg) % 360.0
    return sweep if sweep > EPS else 360.0


# ---- lines --------------------------------------------------------------


def line_through(p, q):
    """Return (a, b, c) for the line a*x + b*y + c = 0 through p and q."""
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
    denom = dot(d, d)
    if denom <= EPS:
        raise DegenerateError("coincident points define no line")
    t = dot(sub(p, a), d) / denom
    return lerp(a, b, t)


def intersect_lines(l1, l2):
    """l1, l2 are (a, b, c) triples; returns the intersection point."""
    a1, b1, c1 = l1
    a2, b2, c2 = l2
    det = a1 * b2 - a2 * b1
    if abs(det) <= EPS:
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
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if abs(d) <= EPS:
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
    if abs(total) <= EPS:
        raise DegenerateError("degenerate triangle")
    wa = cross(sub(b, p), sub(c, p)) / total
    wb = cross(sub(c, p), sub(a, p)) / total
    wc = cross(sub(a, p), sub(b, p)) / total
    return wa, wb, wc


def incenter(a, b, c):
    la, lb, lc = sides(a, b, c)
    return barycentric(a, b, c, (la, lb, lc))


def excenter(a, b, c, which="A"):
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


def harmonic_conjugate(a, b, c):
    """Point d on line abc with cross ratio (a, b; c, d) = -1."""
    d = sub(b, a)
    if dot(d, d) <= EPS:
        raise DegenerateError("coincident points define no line")
    t_c = dot(sub(c, a), d) / dot(d, d)
    denom = 2 * t_c - 1
    if abs(denom) <= EPS:
        raise DegenerateError("harmonic conjugate is at infinity")
    return lerp(a, b, t_c / denom)


def inverse_in_circle(p, circle):
    center, r = circle["center"], circle["r"]
    v = sub(p, center)
    d2 = dot(v, v)
    if d2 <= EPS:
        raise DegenerateError("point is the centre of inversion")
    return add(center, scale(v, r * r / d2))


def pole_of_line(circle, a, b):
    """Pole of the line ab with respect to a circle."""
    center, r = circle["center"], circle["r"]
    n = perp(unit(sub(b, a)))
    denom = dot(n, sub(a, center))
    if abs(denom) <= EPS:
        raise DegenerateError("line through the centre has no finite pole")
    lam = (r * r) / denom
    return add(center, scale(n, lam))


def tangent_point(p, circle, which=0):
    """Point where a tangent from p touches the circle."""
    center, r = circle["center"], circle["r"]
    v = sub(p, center)
    d = norm(v)
    if d <= r + EPS:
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
    f = sub(a, center)
    proj = dot(f, d)
    perp2 = dot(f, f) - proj * proj
    disc = r * r - perp2
    if disc < -EPS:
        raise DegenerateError("line misses the circle")
    disc = max(disc, 0.0)
    h = math.sqrt(disc)
    base = add(a, scale(d, proj))
    p1 = add(base, scale(d, h))
    p2 = add(base, scale(d, -h))
    if disc <= EPS:
        return [p1]
    return sorted([p1, p2], key=lambda p: (p[0], p[1]))
