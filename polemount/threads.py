"""Print-friendly screw threads.

All threads here use a symmetric trapezoid with 45 degree flanks, so a thread
printed with its axis vertical never overhangs by more than 45 degrees and
needs no support.  An internal thread is the same profile pushed radially
outward by ``clearance``; with 45 degree flanks that also opens the same gap
axially on each flank.

Conventions
-----------
* Threads are right-handed, axis +Z, starting at z = 0.
* ``external()`` and ``internal()`` built at the same origin mesh with each
  other.  A nut moved along the axis by ``dz`` must also be turned by
  ``mate_angle(spec, dz)`` degrees to stay meshed (that is just what a screw
  does).
"""

from __future__ import annotations

from dataclasses import dataclass

from bd_warehouse.thread import Thread
from build123d import Rot

from .geom import box, cyl_z, revolve_z


@dataclass(frozen=True)
class ThreadSpec:
    major_d: float  # external thread crest diameter
    pitch: float
    depth: float  # radial thread height
    crest: float  # width of the flat on the crest

    def __post_init__(self):
        if self.root_flat <= 0.05:
            raise ValueError(f"thread profile does not fit in its pitch: {self}")

    @property
    def r_major(self) -> float:
        return self.major_d / 2

    @property
    def r_minor(self) -> float:
        return self.major_d / 2 - self.depth

    @property
    def root_flat(self) -> float:
        return self.pitch - self.crest - 2 * self.depth


#: The one small thread used for every bolt and thumbscrew in the project.
M12 = ThreadSpec(major_d=12.0, pitch=3.0, depth=1.2, crest=0.3)


def collet_thread(r_root: float) -> ThreadSpec:
    """Coarse thread cut on the outside of the pole socket."""
    depth = 1.6
    return ThreadSpec(major_d=2 * (r_root + depth), pitch=4.0, depth=depth, crest=0.4)


def mate_angle(spec: ThreadSpec, dz: float) -> float:
    """Degrees a mating part must turn when shifted ``dz`` along the axis."""
    return 360.0 * dz / spec.pitch


def external(spec: ThreadSpec, length: float, lead_in: float = 1.0):
    """Threaded rod from z=0 to z=length, with a lead-in chamfer at the top."""
    ridge = Thread(
        apex_radius=spec.r_major,
        apex_width=spec.crest,
        root_radius=spec.r_minor,
        root_width=spec.crest + 2 * spec.depth,
        pitch=spec.pitch,
        length=length,
        end_finishes=("fade", "fade"),
    )
    rod = cyl_z(spec.r_minor, 0, length) + ridge
    if lead_in > 0:
        c = min(lead_in + spec.depth, length / 2)
        rm = spec.r_major + 0.5
        rod = rod & revolve_z(
            [(0, -1), (rm, -1), (rm, length - c), (rm - c, length), (0, length)]
        )
    return rod


def external_ridge(spec: ThreadSpec, length: float):
    """Just the helical ridge (to fuse onto a hollow body)."""
    return Thread(
        apex_radius=spec.r_major,
        apex_width=spec.crest,
        root_radius=spec.r_minor,
        root_width=spec.crest + 2 * spec.depth,
        pitch=spec.pitch,
        length=length,
        end_finishes=("fade", "fade"),
    )


def internal_ridge(spec: ThreadSpec, length: float, clearance: float):
    """Helical ridge of a nut; fuse it into a bore of ``bore_radius()``."""
    ridge = Thread(
        apex_radius=spec.r_minor + clearance,
        apex_width=spec.root_flat,
        root_radius=spec.r_major + clearance,
        root_width=spec.root_flat + 2 * spec.depth,
        pitch=spec.pitch,
        length=length,
        end_finishes=("fade", "fade"),
    )
    # Half a turn puts the nut ridge in the groove of the screw.
    return Rot(0, 0, 180) * ridge


def bore_radius(spec: ThreadSpec, clearance: float) -> float:
    return spec.r_major + clearance


def tap_tools(spec: ThreadSpec, length: float, clearance: float, entry_chamfer: float = 1.0):
    """(cutter, ridge) for a threaded hole along +Z from z = 0.

    Subtract the cutter from a body, then add the ridge.  Both can be moved
    with the same transform first to tap a hole in any direction.
    """
    r = bore_radius(spec, clearance)
    c = entry_chamfer
    cutter = revolve_z(
        [(0, -0.01), (r + c, -0.01), (r, c), (r, length + 0.01), (0, length + 0.01)]
        if c > 0
        else [(0, -0.01), (r, -0.01), (r, length + 0.01), (0, length + 0.01)]
    )
    return cutter, internal_ridge(spec, length, clearance)


def tapped(body, spec: ThreadSpec, z0: float, length: float, clearance: float,
           x: float = 0.0, y: float = 0.0, entry_chamfer: float = 1.0):
    """Cut a threaded hole (axis +Z at x, y; from z0 up) into ``body``."""
    from build123d import Pos

    cutter, ridge = tap_tools(spec, length, clearance, entry_chamfer)
    at = Pos(x, y, z0)
    return body - at * cutter + at * ridge


def side_flats(rod, across: float, z0: float, z1: float):
    """Flatten two opposite sides (normal to Y) so a rod can print lying down."""
    return rod & box(-100, 100, -across / 2, across / 2, z0, z1)
