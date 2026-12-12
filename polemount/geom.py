"""Small geometry helpers on top of build123d (algebra mode).

Every helper takes explicit world coordinates so that part code reads like a
dimensioned drawing and never depends on implicit workplane orientation.
"""

from __future__ import annotations

from build123d import Axis, Box, Circle, Cylinder, Plane, Polygon, Pos, extrude, make_hull, revolve

Pt = tuple[float, float]


def reframe(obj, x_dir, z_dir):
    """Re-express a solid built in XY/+Z in a frame with the given axes."""
    return Plane(origin=(0, 0, 0), x_dir=x_dir, z_dir=z_dir).location * obj


def _extrude(sketch, z0: float, z1: float):
    if z1 <= z0:
        raise ValueError(f"empty extrusion {z0}..{z1}")
    return Pos(0, 0, z0) * extrude(sketch, z1 - z0, dir=(0, 0, 1))


def prism_xy(pts: list[Pt], z0: float, z1: float):
    """Polygon given as (x, y) points, extruded from z0 to z1."""
    return _extrude(Polygon(*pts, align=None), z0, z1)


def prism_xz(pts: list[Pt], y0: float, y1: float):
    """Polygon given as (x, z) points, extruded from y0 to y1."""
    return reframe(_extrude(Polygon(*pts, align=None), -y1, -y0), (1, 0, 0), (0, -1, 0))


def prism_yz(pts: list[Pt], x0: float, x1: float):
    """Polygon given as (y, z) points, extruded from x0 to x1."""
    return reframe(_extrude(Polygon(*pts, align=None), x0, x1), (0, 1, 0), (1, 0, 0))


def sketch_xy(sketch, z0: float, z1: float):
    """A build123d sketch in (x, y), extruded from z0 to z1."""
    return _extrude(sketch, z0, z1)


def sketch_xz(sketch, y0: float, y1: float):
    """A sketch whose local (x, y) mean world (x, z), extruded y0..y1."""
    return reframe(_extrude(sketch, -y1, -y0), (1, 0, 0), (0, -1, 0))


def sketch_yz(sketch, x0: float, x1: float):
    """A sketch whose local (x, y) mean world (y, z), extruded x0..x1."""
    return reframe(_extrude(sketch, x0, x1), (0, 1, 0), (1, 0, 0))


def box(x0, x1, y0, y1, z0, z1):
    if x1 <= x0 or y1 <= y0 or z1 <= z0:
        raise ValueError(f"empty box {(x0, x1, y0, y1, z0, z1)}")
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(
        x1 - x0, y1 - y0, z1 - z0
    )


def cyl_z(r, z0, z1, x=0.0, y=0.0):
    if z1 <= z0 or r <= 0:
        raise ValueError(f"empty cylinder r={r} {z0}..{z1}")
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(r, z1 - z0)


def cyl_x(r, x0, x1, y=0.0, z=0.0):
    return Pos(0, y, z) * reframe(cyl_z(r, x0, x1), (0, 1, 0), (1, 0, 0))


def cyl_y(r, y0, y1, x=0.0, z=0.0):
    return Pos(x, 0, z) * reframe(cyl_z(r, -y1, -y0), (1, 0, 0), (0, -1, 0))


def teardrop_x(r, x0, x1, y=0.0, z=0.0, peak=1.0):
    """Hole along X whose roof is a 45 degree peak, so it prints lying down.

    ``peak`` is +1 when the printer's "up" is +Z for this hole, -1 for -Z.
    """
    import math

    k = r / math.sqrt(2)
    roof = prism_yz([(y + k, z + peak * k), (y, z + peak * r * math.sqrt(2)), (y - k, z + peak * k)], x0, x1)
    return cyl_x(r, x0, x1, y, z) + roof


def revolve_z(profile_rz: list[Pt]):
    """Revolve a closed (r, z) profile around the Z axis."""
    face = Plane.XZ * Polygon(*profile_rz, align=None)
    return revolve(face, Axis.Z)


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


