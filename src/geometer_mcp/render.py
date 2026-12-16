"""Rendering a figure to PNG and SVG.

The renderer draws every kind of object the engine holds. It is deliberately
deterministic: the same figure always produces the same bytes, so a saved
picture can be compared against a fresh one.
"""

from __future__ import annotations

import io
import math

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Circle, FancyArrow, Polygon

from .core import Figure

# colours and styles
POINT_COLOR = "#1f2933"
LABEL_COLOR = "#52606d"
LINE_COLOR = "#3b6ea5"
SEGMENT_COLOR = "#3b6ea5"
CIRCLE_COLOR = "#c05621"
ARC_COLOR = "#c05621"
POLYGON_COLOR = "#3b6ea5"
CONIC_COLOR = "#805ad5"
LOCUS_COLOR = "#2c7a7b"
POINT_LIST_COLOR = "#2c7a7b"
VECTOR_COLOR = "#2f855a"
MEASUREMENT_COLOR = "#6b46c1"
PREDICATE_COLOR = "#6b46c1"

POINT_SIZE = 28
LINE_WIDTH = 1.6
CIRCLE_WIDTH = 1.4


def _points_of(obj):
    """The points an object is drawn from, or None."""
    st = obj.state
    if "x" in st and "y" in st:
        return [(st["x"], st["y"])]
    return None


def _collect_points(figure: Figure) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for obj in figure.objs.values():
        st = obj.state
        if "x" in st and "y" in st and "a" in st and "b" in st:
            pts.append(tuple(st["a"]))
            pts.append(tuple(st["b"]))
        elif "x" in st and "y" in st:
            pts.append((st["x"], st["y"]))
        elif "a" in st and "b" in st:
            pts.append(tuple(st["a"]))
            pts.append(tuple(st["b"]))
        elif "center" in st and "r" in st:
            cx, cy = st["center"]
            pts.extend([(cx - st["r"], cy - st["r"]), (cx + st["r"], cy + st["r"])])
        elif "branches" in st:
            for branch in st["branches"]:
                pts.extend(tuple(p) for p in branch)
        elif "points" in st:
            pts.extend(tuple(p) for p in st["points"])
        elif "pts" in st:
            pts.extend(tuple(p) for p in st["pts"])
    return pts


def _bounds(figure: Figure):
    pts = _collect_points(figure)
    if not pts:
        return (-1.0, 1.0, -1.0, 1.0)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    width = x1 - x0
    height = y1 - y0
    if width <= 0 and height <= 0:
        width = height = 1.0
    pad = 0.15 * max(width, height)
    return (x0 - pad, x1 + pad, y0 - pad, y1 + pad)


def _line_endpoints(a, b, bounds):
    """Extend the line through a and b to the edges of the view."""
    x0, x1, y0, y1 = bounds
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    if abs(dx) < 1e-15 and abs(dy) < 1e-15:
        return a, b
    # find where the line meets the view rectangle
    ts = []
    for lo, hi, p, q in (
        (x0, x1, a[0], dx),
        (x1, x0, a[0], dx),
        (y0, y1, a[1], dy),
        (y1, y0, a[1], dy),
    ):
        if abs(q) > 1e-15:
            t = (lo - p) / q
            if t >= 0:
                ts.append(t)
    if not ts:
        return a, b
    t = max(ts)
    return a, (a[0] + t * dx, a[1] + t * dy)


def _annotate_label(ax, text, x, y):
    ax.annotate(
        text,
        (x, y),
        textcoords="offset points",
        xytext=(6, 6),
        fontsize=9,
        color=LABEL_COLOR,
    )


def _draw_object(ax, obj, bounds, labels: bool):
    st = obj.state
    kind = obj.kind

    if "x" in st and "y" in st and "a" in st and "b" in st:
        a = tuple(st["a"])
        b = tuple(st["b"])
        ax.add_patch(
            FancyArrow(
                a[0],
                a[1],
                b[0] - a[0],
                b[1] - a[1],
                width=0.015,
                length_includes_head=True,
                color=VECTOR_COLOR,
                zorder=2,
            )
        )
        if labels and obj.label:
            _annotate_label(ax, obj.label, (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        return

    if "x" in st and "y" in st:
        ax.plot(
            [st["x"]],
            [st["y"]],
            marker="o",
            markersize=POINT_SIZE / 14,
            color=POINT_COLOR,
            zorder=3,
        )
        if labels and obj.label:
            _annotate_label(ax, obj.label, st["x"], st["y"])
        return

    if "lines" in st:
        for line in st["lines"]:
            _draw_line(ax, line["a"], line["b"], bounds, LINE_COLOR, LINE_WIDTH, zorder=1)
        if labels and obj.label and st["lines"]:
            line = st["lines"][0]
            mid = ((line["a"][0] + line["b"][0]) / 2.0, (line["a"][1] + line["b"][1]) / 2.0)
            _annotate_label(ax, obj.label, *mid)
        return

    if "branches" in st:
        for branch in st["branches"]:
            if len(branch) >= 2:
                ax.plot(
                    [p[0] for p in branch],
                    [p[1] for p in branch],
                    color=CONIC_COLOR,
                    linewidth=LINE_WIDTH,
                    zorder=2,
                )
        branches = [branch for branch in st["branches"] if len(branch) >= 2]
        if labels and obj.label and branches:
            branch = branches[0]
            mid = branch[len(branch) // 2]
            _annotate_label(ax, obj.label, mid[0], mid[1])
        return

    if "points" in st:
        for p in st["points"]:
            ax.plot(
                [p[0]], [p[1]], marker="o", markersize=POINT_SIZE / 20,
                color=POINT_LIST_COLOR, zorder=3,
            )
        if labels and obj.label and st["points"]:
            points = [tuple(p) for p in st["points"]]
            cx = sum(p[0] for p in points) / len(points)
            cy = sum(p[1] for p in points) / len(points)
            _annotate_label(ax, obj.label, cx, cy)
        return

    if "pts" in st and kind == "locus":
        pts = [tuple(p) for p in st["pts"]]
        if len(pts) >= 2:
            ax.plot(
                [p[0] for p in pts],
                [p[1] for p in pts],
                color=LOCUS_COLOR,
                linewidth=LINE_WIDTH,
                zorder=2,
            )
            if labels and obj.label:
                mid = pts[len(pts) // 2]
                _annotate_label(ax, obj.label, mid[0], mid[1])
        return

    if "pts" in st:
        pts = [tuple(p) for p in st["pts"]]
        ax.add_patch(
            Polygon(
                pts,
                closed=True,
                fill=False,
                edgecolor=POLYGON_COLOR,
                linewidth=LINE_WIDTH,
                zorder=1,
            )
        )
        for p in pts:
            ax.plot(
                [p[0]], [p[1]], marker="o", markersize=POINT_SIZE / 20, color=POLYGON_COLOR, zorder=3
            )
        if labels and obj.label and pts:
            cx = sum(p[0] for p in pts) / len(pts)
            cy = sum(p[1] for p in pts) / len(pts)
            _annotate_label(ax, obj.label, cx, cy)
        return

    if "center" in st and "r" in st and "start" in st:
        centre = tuple(st["center"])
        start = st["start"]
        end = st["end"]
        # Matplotlib draws counter-clockwise; a clockwise arc is the same set
        # drawn from its other end.
        if st.get("ccw", True):
            theta1, sweep = start, (end - start) % 360.0
        else:
            theta1, sweep = end, (start - end) % 360.0
        if sweep <= 0:
            sweep = 360.0
        ax.add_patch(
            Arc(
                centre,
                2 * st["r"],
                2 * st["r"],
                theta1=theta1,
                theta2=theta1 + sweep,
                color=ARC_COLOR,
                linewidth=CIRCLE_WIDTH,
                zorder=2,
            )
        )
        if labels and obj.label:
            mid = math.radians(theta1 + sweep / 2.0)
            _annotate_label(
                ax,
                obj.label,
                centre[0] + st["r"] * math.cos(mid),
                centre[1] + st["r"] * math.sin(mid),
            )
        return

    if "center" in st and "r" in st:
        centre = tuple(st["center"])
        ax.add_patch(
            Circle(
                centre,
                st["r"],
                fill=False,
                edgecolor=CIRCLE_COLOR,
                linewidth=CIRCLE_WIDTH,
                zorder=2,
            )
        )
        if labels and obj.label:
            angle = math.radians(45.0)
            _annotate_label(
                ax,
                obj.label,
                centre[0] + st["r"] * math.cos(angle),
                centre[1] + st["r"] * math.sin(angle),
            )
        return

    if "a" in st and "b" in st:
        a = tuple(st["a"])
        b = tuple(st["b"])
        if kind == "line":
            _draw_line(ax, a, b, bounds, LINE_COLOR, LINE_WIDTH, zorder=1)
        elif kind == "ray":
            end = _line_endpoints(a, b, bounds)[1]
            ax.plot([a[0], end[0]], [a[1], end[1]], color=LINE_COLOR, linewidth=LINE_WIDTH, zorder=1)
        elif kind == "vector":
            ax.add_patch(
                FancyArrow(
                    a[0],
                    a[1],
                    b[0] - a[0],
                    b[1] - a[1],
                    width=0.015,
                    length_includes_head=True,
                    color=VECTOR_COLOR,
                    zorder=2,
                )
            )
        else:  # segment
            ax.plot([a[0], b[0]], [a[1], b[1]], color=SEGMENT_COLOR, linewidth=LINE_WIDTH, zorder=1)
        if labels and obj.label:
            _annotate_label(ax, obj.label, (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        return

    if "value" in st and "kind" in st:
        # a measurement or a predicate: mark it in the summary only
        return


def _draw_line(ax, a, b, bounds, color, width, zorder=1):
    start, end = _line_endpoints(tuple(a), tuple(b), bounds)
    ax.plot([start[0], end[0]], [start[1], end[1]], color=color, linewidth=width, zorder=zorder)


def _summary(figure: Figure, measurements) -> str:
    lines = ["# figure summary", ""]
    lines.append(f"objects: {len(figure.objs)}")
    lines.append("")
    lines.append("| id | kind | label | state |")
    lines.append("|---|---|---|---|")
    for obj in sorted(figure.objs.values(), key=lambda o: o.id):
        label = obj.label or ""
        state = _state_text(obj)
        lines.append(f"| {obj.id} | {obj.kind} | {label} | {state} |")

    if measurements:
        lines.append("")
        lines.append("## measurements")
        lines.append("")
        from .rel.evaluate import evaluate, parse

        for spec in measurements:
            try:
                value = evaluate(parse(spec), figure)
                if isinstance(value, bool):
                    lines.append(f"- `{spec}`: {value}")
                elif isinstance(value, (int, float)):
                    lines.append(f"- `{spec}`: {value:.12g}")
                else:
                    raise TypeError(
                        "expression did not evaluate to a number or a relation"
                    )
            except Exception as exc:  # noqa: BLE001 - a bad expression is reported, not fatal
                lines.append(f"- `{spec}`: error: {exc}")

    return "\n".join(lines)


def _state_text(obj) -> str:
    st = obj.state
    if not st:
        return ""
    parts = []
    for key in sorted(st):
        value = st[key]
        if isinstance(value, float):
            parts.append(f"{key}={value:.6g}")
        elif isinstance(value, (int, bool)):
            parts.append(f"{key}={value}")
        elif isinstance(value, tuple) and len(value) == 2:
            parts.append(f"{key}=({value[0]:.6g}, {value[1]:.6g})")
        else:
            parts.append(f"{key}=...")
    return " ".join(parts)


def build_figure(
    figure: Figure,
    labels: bool = True,
    size=(800, 600),
    title: str | None = None,
    show_axes: bool = False,
):
    """Build the matplotlib figure for a geometer figure.

    Returns ``(matplotlib_figure, axes)``. The caller is responsible for
    closing the figure.
    """
    bounds = _bounds(figure)
    fig, ax = plt.subplots(figsize=(size[0] / 100, size[1] / 100), dpi=100)

    for obj in figure.objs.values():
        _draw_object(ax, obj, bounds, labels)

    ax.set_xlim(bounds[0], bounds[1])
    ax.set_ylim(bounds[2], bounds[3])
    # ``box`` keeps the requested data limits and shrinks the axes box instead;
    # ``datalim`` silently overrides the limits, which makes the saved view
    # depend on matplotlib's layout choices.
    ax.set_aspect("equal", adjustable="box")
    if show_axes:
        ax.grid(True, color="#cbd2d9", linewidth=0.6, alpha=0.8)
        ax.tick_params(labelsize=8, colors="#52606d")
        for spine in ax.spines.values():
            spine.set_color("#9aa5b1")
    else:
        ax.axis("off")
    if title:
        ax.set_title(str(title), fontsize=12, color="#1f2933")
    fig.patch.set_facecolor("white")
    return fig, ax


def render_snapshot(
    figure: Figure,
    labels: bool = True,
    measurements=None,
    size=(800, 600),
    title: str | None = None,
    show_axes: bool = False,
) -> tuple[bytes, str, str]:
    """Render a figure.

    Returns ``(png_bytes, svg_text, summary_text)``. The PNG is what the model
    looks at; the SVG is what a person would save; the summary is the textual
    description of the figure.
    """
    fig, _ax = build_figure(
        figure, labels=labels, size=size, title=title, show_axes=show_axes
    )

    png_buffer = io.BytesIO()
    fig.savefig(png_buffer, format="png", facecolor="white", metadata={"Software": None})
    png = png_buffer.getvalue()

    svg_buffer = io.StringIO()
    # Matplotlib salts the SVG element ids with this value; without a fixed
    # salt every render gets fresh random ids and the bytes differ.
    with matplotlib.rc_context({"svg.hashsalt": "geometer"}):
        fig.savefig(svg_buffer, format="svg", facecolor="white", metadata={"Date": None})
    svg = svg_buffer.getvalue()

    plt.close(fig)

    return png, svg, _summary(figure, measurements)
