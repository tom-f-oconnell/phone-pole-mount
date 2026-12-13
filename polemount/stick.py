"""Stick clip clamp: a short stub of pole beside a stick clip's head, for the
pole base to clamp onto.

Frame: the base frame (tilt axis X through the origin; the stub stands where
the pole would, on the Z axis, and ends where the pole would stop in the
base's socket).  The stick's top section runs parallel to it at y =
``offset``.

A stick clip's head sits on the end of its top section and does not come off
(the Beta Stick's is riveted or pinned on), so the mount cannot take the end
of the stick as it takes a pole.  Instead a two-piece clamp grips the top
section just below the head, and an arm carries a stub of the pole's diameter
out to the side, far enough that the clip head and the mounted head pass each
other.  The pole base clamps the stub at any angle, so it can be turned until
the clip head is behind the phone's screen, or behind the brush.

The clamp's two halves are drawn together by two thumbscrews, one each side
of the tube; the halves stop ``GAP`` apart on a tube of the nominal size, so
the clamp takes tubes a little thinner too.
"""

from __future__ import annotations

from dataclasses import dataclass

from build123d import Plane, Pos, Rot

from . import base, threads
from .geom import box, cyl_z, prism_xy, revolve_z, teardrop_x
from .joint import THUMB_KNOB_T, thumbscrew
from .params import Params
from .threads import M12

BORE_EXTRA = 0.25  # radial gap around a tube of the nominal size
GAP = 3.0  # between the halves on a tube of the nominal size
SCREW_WALL = 1.2  # between the tube and a screw's clearance hole
FLANGE = 10.5  # flange half width around each screw
TAP_LEN = 10.0  # thread in the clamp half
OVERTRAVEL = 8.0  # room past the thread for the screw tip on a thin tube
CAP_BACK = 4.0  # cap wall behind the tube
HEIGHT = 36.0  # of the clamp along the tube
BELOW_NUT = 3.0  # clamp top below the collet nut and finger tips
RELIEF_HALF = 3.6  # as for the phone tower: no thread in the roof of the hole
KNOB_R = 12.0  # the clamp screws' knobs (as small as the brush screws')


@dataclass(frozen=True)
class Clamp:
    """Derived dimensions of the stick clamp (base frame)."""

    r_tube: float
    r_bore: float
    r_stub: float
    offset: float  # stick axis from the stub axis, along +y
    x_screw: float  # screws at x = +-x_screw
    z0: float  # clamp bottom (on the bed)
    z1: float  # clamp top
    z_stub: float  # stub top
    screw_len: float

    @property
    def y_main(self) -> float:
        """Split face of the clamp half that carries the stub."""
        return self.offset - GAP / 2

    @property
    def y_cap(self) -> float:
        """Split face of the cap."""
        return self.offset + GAP / 2

    @property
    def y_back(self) -> float:
        """Back of the cap, where the screw knobs bear."""
        return self.offset + self.r_bore + CAP_BACK

    @property
    def x_flange(self) -> float:
        return self.x_screw + FLANGE

    @property
    def z_screw(self) -> float:
        return (self.z0 + self.z1) / 2

    @property
    def tube_range(self) -> tuple[float, float]:
        """Thinnest and thickest tube diameter the clamp grips."""
        return 2 * (self.r_bore - GAP / 2), 2 * self.r_bore


def nut_bottom(p: Params) -> float:
    """Lowest point of the collet nut on the pole base, hand tight."""
    s = base.socket(p)
    return s.z_thread_top - base.NUT_GAP - base.nut_length(s, p)


def clamp_dims(p: Params, offset: float) -> Clamp:
    """``offset`` (stick axis to stub axis) comes from the heads' reach, which
    ``assembly.stick_offset`` measures."""
    s = base.socket(p)
    r_tube = p.stick.tube_diameter / 2
    r_bore = r_tube + BORE_EXTRA
    r_hole = M12.r_major + p.fit.hole_clearance
    z1 = min(s.z_tip, nut_bottom(p)) - BELOW_NUT
    x_screw = r_bore + SCREW_WALL + r_hole
    y_back = offset + r_bore + CAP_BACK
    return Clamp(
        r_tube=r_tube,
        r_bore=r_bore,
        r_stub=s.r_pole,
        offset=offset,
        x_screw=x_screw,
        z0=z1 - HEIGHT,
        z1=z1,
        z_stub=s.z_bore_top - 0.2,
        # Through the cap and the gap, then the whole thread and 1 mm more.
        screw_len=float(round(y_back - (offset - GAP / 2) + TAP_LEN + 1.0)),
    )


def _along_minus_y():
    """Location that lays a +Z modelled screw or tap along -Y."""
    return Plane(origin=(0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)).location


def _chamfered_rect(x0, x1, y0, y1, k):
    return [(x0 + k, y0), (x1 - k, y0), (x1, y0 + k), (x1, y1 - k), (x1 - k, y1), (x0 + k, y1), (x0, y1 - k), (x0, y0 + k)]


def stick_clamp(p: Params, offset: float):
    """Clamp half with the arm and stub, as printed: standing on its bottom."""
    k = clamp_dims(p, offset)
    c = p.fit.thread_clearance
    y_rear = k.y_main - TAP_LEN - OVERTRAVEL
    block = prism_xy(_chamfered_rect(-k.x_flange, k.x_flange, y_rear, k.y_main, 2.0), k.z0, k.z1)
    arm = box(-k.r_stub, k.r_stub, 0, y_rear + 1.0, k.z0, k.z1)
    stub = revolve_z(
        [(0, k.z0), (k.r_stub, k.z0), (k.r_stub, k.z_stub - 1.0), (k.r_stub - 1.0, k.z_stub), (0, k.z_stub)]
    )
    body = block + arm + stub
    body = body - cyl_z(k.r_bore, k.z0 - 1, k.z1 + 1, 0, k.offset)
    rb = threads.bore_radius(M12, c)
    cutter, ridge = threads.tap_tools(M12, TAP_LEN, c)
    for x in (-k.x_screw, k.x_screw):
        at = Pos(x, k.y_main, k.z_screw) * _along_minus_y()
        body = body - at * cutter + at * ridge
        # Past the thread, room for the screw tip when the clamp closes on a
        # thinner tube.
        body = body - Pos(x, 0, 0) * Rot(0, 0, 90) * teardrop_x(rb + 0.3, y_rear - 1, k.y_main - TAP_LEN + 0.5, 0, k.z_screw)
        body = body - box(x - RELIEF_HALF, x + RELIEF_HALF, k.y_main - TAP_LEN - 0.5, k.y_main + 1, k.z_screw - rb, k.z_screw + rb)
    return body


def stick_clamp_cap(p: Params, offset: float):
    """The other clamp half, as printed: standing on its bottom."""
    k = clamp_dims(p, offset)
    body = prism_xy(_chamfered_rect(-k.x_flange, k.x_flange, k.y_cap, k.y_back, 2.0), k.z0, k.z1)
    body = body - cyl_z(k.r_bore, k.z0 - 1, k.z1 + 1, 0, k.offset)
    r_hole = M12.r_major + p.fit.hole_clearance
    for x in (-k.x_screw, k.x_screw):
        body = body - Pos(x, 0, 0) * Rot(0, 0, 90) * teardrop_x(r_hole, k.y_cap - 1, k.y_back + 1, 0, k.z_screw)
    return body


def stick_screw(p: Params, offset: float):
    """Thumbscrew that draws the clamp halves together (print pose: on its knob)."""
    return thumbscrew(clamp_dims(p, offset).screw_len, tip="flat", knob_r=KNOB_R)


def screw_pose(p: Params, offset: float, x_sign: int, closed: float = 0.0):
    """A clamp screw home against the cap, the cap ``closed`` mm toward the stub."""
    k = clamp_dims(p, offset)
    y_origin = k.y_back - closed  # thread origin, at the knob's face
    turn = threads.mate_angle(M12, k.y_main - y_origin)
    return Pos(x_sign * k.x_screw, y_origin, k.z_screw) * _along_minus_y() * Pos(0, 0, -THUMB_KNOB_T) * Rot(0, 0, turn)


def stick_stand_in(p: Params, offset: float, head_height: float, tube_length: float):
    """(top section of the stick, clip head) for pictures and checks.

    The clip head is a plain cylinder as wide as ``stick.head_width``, from
    just above the clamp: a stand-in for the space a real one takes.
    """
    k = clamp_dims(p, offset)
    tube = cyl_z(k.r_tube, k.z0 - tube_length, k.z1 + 1.0, 0, k.offset)
    head = cyl_z(p.stick.head_width / 2, k.z1 + 1.0, k.z1 + 1.0 + head_height, 0, k.offset)
    return tube, head

