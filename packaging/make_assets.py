"""Generate the plugin icon and logo."""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon

ASSETS = Path(__file__).resolve().parent / "plugin" / "assets"


def draw(size: int, path: Path) -> None:
    fig = plt.figure(figsize=(size / 100, size / 100), dpi=100)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
    ax.set_xlim(-1.25, 1.25)
    ax.set_ylim(-1.25, 1.25)
    ax.axis("off")
    fig.patch.set_facecolor("#0b1b33")
    ax.set_facecolor("#0b1b33")

    ax.add_patch(Circle((0.0, 0.0), 1.0, fill=False, edgecolor="#8ab4ff", linewidth=size / 110))
    angles = [math.radians(a) for a in (90.0, 162.0, 234.0, 306.0, 18.0)]
    points = [(math.cos(a), math.sin(a)) for a in angles]
    ax.add_patch(Polygon(points, closed=True, fill=False, edgecolor="#ffffff", linewidth=size / 150))
    for x, y in points:
        ax.plot([x], [y], marker="o", color="#ffd166", markersize=size / 42)

    p_angle = math.radians(198.0)
    px, py = math.cos(p_angle), math.sin(p_angle)
    ax.plot([px, points[0][0]], [py, points[0][1]], color="#ff5d73", linewidth=size / 240)
    ax.plot([px, points[3][0]], [py, points[3][1]], color="#ff5d73", linewidth=size / 240)
    ax.plot([px], [py], marker="o", color="#ff5d73", markersize=size / 30)

    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    draw(512, ASSETS / "icon.png")
    draw(512, ASSETS / "logo.png")
    print(f"wrote {ASSETS / 'icon.png'} and {ASSETS / 'logo.png'}")


if __name__ == "__main__":
    main()
