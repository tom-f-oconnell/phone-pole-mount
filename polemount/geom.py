"""Geometry helpers: the shared ones (cad-build), and one only used here."""

from __future__ import annotations

from build123d import Circle, Polygon, Pos, make_hull
from cad_build.geom import (  # noqa: F401
    Pt,
    box,
    cyl_x,
    cyl_y,
    cyl_z,
    prism_xy,
    prism_xz,
    prism_yz,
    reframe,
    sketch_xy,
    sketch_xz,
    sketch_yz,
    teardrop_x,
)
from cad_build.geom import revolve_rz as revolve_z  # noqa: F401


def hull_disc_segment(cx, cy, r, p0: Pt, p1: Pt):
    """Sketch: convex hull of a disc and a straight segment (a lug outline)."""
    disc = Pos(cx, cy) * Circle(r)
    # A hair-thin quad stands in for the segment so make_hull has edges to use.
    mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
    ox, oy = cx - mx, cy - my
    m = (ox * ox + oy * oy) ** 0.5
    ex, ey = ox / m * 0.05, oy / m * 0.05
    quad = Polygon(p0, p1, (p1[0] + ex, p1[1] + ey), (p0[0] + ex, p0[1] + ey), align=None)
    return make_hull(disc.edges() + quad.edges())


