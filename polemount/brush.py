"""Brush holder: a sleeve for the brush handle on a tilt lug.

Frame: the base frame (tilt axis = X through the origin) with the holder
upright, i.e. the brush handle points along +Z and its bristles face +Y.

The handle slides into a closed-bottom sleeve.  The two thumbscrews come in
through the back wall (-Y, so they stay clear of the rock being brushed) and
press the handle's broad back face against a row of barbs on the front wall.
So the handle sits tight in the direction scrubbing pushes it, and cannot
work its way out.
"""

from __future__ import annotations

from dataclasses import dataclass

from build123d import Plane, Pos, Rot

from . import threads
from .geom import box, cyl_x, cyl_y, cyl_z, hull_disc_segment, prism_xy, prism_xz, prism_yz, sketch_yz
from .joint import JOINT, THUMB_KNOB_T, teeth_facing_minus_x, thumbscrew
from .params import Params
from .threads import M12

WALL = 4.0
FLOOR = 8.0
BOSS_H = 6.0
SCREW_TRAVEL = 10.0  # the screws reach handles this much thinner than the sleeve
BARB = 0.6
KNOB_R = 12.0  # smaller knobs so the two screws can sit close together
RELIEF_HALF = 3.6  # as for the phone tower: no thread in the roof or floor of the holes
TO_Y = Plane(origin=(0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, 1, 0)).location  # screw axis along +y


@dataclass(frozen=True)
class Holder:
    wi: float  # pocket size along x (handle width + 1)
    ti: float  # pocket size along y (handle thickness + 1)
    x0: float
    x1: float
    yh: float
    z0: float
    z_floor: float
    z1: float
    boss_r: float
    y_boss: float  # boss face the screws go in from
    boss_z: tuple[float, float]
    screw_len: float

    @property
    def thread_len(self) -> float:
        return BOSS_H + WALL

    @property
    def xc(self) -> float:
        """Middle of the pocket across the handle's width (the screw axes)."""
        return (self.x0 + self.x1) / 2

    @property
    def y_wall(self) -> float:
        """Inner face the screws press the handle against (the bristle side)."""
        return self.ti / 2


def holder_dims(p: Params) -> Holder:
    j = JOINT
    b = p.brush
    wi, ti = b.handle_width + 1.0, b.handle_thickness + 1.0
    x1 = j.lug_x1
    x0 = x1 - (wi + 2 * WALL)
    yh = ti / 2 + WALL
    z0 = j.clear_r
    z_floor = z0 + FLOOR
    boss_r = min(10.5, (x1 - x0) / 2)
    spacing = max(2 * KNOB_R + 2.0, 0.48 * b.grip_length)
    mid = z_floor + b.grip_length / 2
    # Slide the pair down into the floor zone if the top boss would stick out.
    mid -= max(0.0, (mid + spacing / 2 + boss_r) - (z_floor + b.grip_length))
    return Holder(
        wi=wi,
        ti=ti,
        x0=x0,
        x1=x1,
        yh=yh,
        z0=z0,
        z_floor=z_floor,
        z1=z_floor + b.grip_length,
        boss_r=boss_r,
        y_boss=-yh - BOSS_H,
        boss_z=(mid - spacing / 2, mid + spacing / 2),
        screw_len=BOSS_H + WALL + SCREW_TRAVEL + 2.0,
    )


def holder(p: Params):
    h = holder_dims(p)
    j = JOINT
    body = box(h.x0, h.x1, -h.yh, h.yh, h.z0, h.z1)
    lug = sketch_yz(
        hull_disc_segment(0, 0, j.lug_r, (-h.yh, h.z0 + 0.5), (h.yh, h.z0 + 0.5)), j.lug_x0, j.lug_x1
    )
    body = body + lug
    # Screw bosses on the back wall.  Each runs on down to the lug side, which
    # is the printer's bed, so nothing under it overhangs.
    for z in h.boss_z:
        body = body + cyl_y(h.boss_r, h.y_boss, -h.yh + 0.5, h.xc, z)
        body = body + box(h.xc, h.x1, h.y_boss, -h.yh + 0.5, z - h.boss_r, z + h.boss_r)
    body = body + [Pos(j.x_pitch, 0, 0) * t for t in teeth_facing_minus_x(j)]
    body = body - cyl_x(M12.r_major + p.fit.hole_clearance, j.lug_x0 - 3, j.lug_x1 + 1)

    # Pocket for the handle, with a funnel at the mouth.
    body = body - box(h.x0 + WALL, h.x1 - WALL, -h.ti / 2, h.ti / 2, h.z_floor, h.z1 + 1)
    m = 1.5
    body = body - prism_xz(
        [
            (h.x0 + WALL - m, h.z1 + 0.01),
            (h.x1 - WALL + m, h.z1 + 0.01),
            (h.x1 - WALL, h.z1 - m),
            (h.x0 + WALL, h.z1 - m),
        ],
        -h.ti / 2,
        h.ti / 2,
    )
    # Barbs on the wall the screws push the handle against.
    yw = h.y_wall
    n = max(3, int(p.brush.grip_length // 12))
    for k in range(n):
        z = h.z_floor + (k + 1) * p.brush.grip_length / (n + 1)
        body = body + prism_yz([(yw + 0.01, z + 2.0), (yw - BARB, z), (yw + 0.01, z)], h.x0 + WALL, h.x1 - WALL)
    # Hole in the floor: chalk dust falls out, and a stuck handle can be poked out.
    xc = h.xc
    r, k = 2.5, 2.5 / 2**0.5
    body = body - cyl_z(r, h.z0 - 1, h.z_floor + 1, xc, 0)
    # (peaked toward -x, which is "up" when the holder is printed)
    body = body - prism_xy([(xc - k, k), (xc - r * 2**0.5, 0), (xc - k, -k)], h.z0 - 1, h.z_floor + 1)

    # Threaded holes for the two thumbscrews.
    cutter, ridge = threads.tap_tools(M12, h.thread_len, p.fit.thread_clearance)
    rb = threads.bore_radius(M12, p.fit.thread_clearance)
    for z in h.boss_z:
        at = Pos(h.xc, h.y_boss, z) * TO_Y
        body = body - at * cutter + at * ridge
        # The holes lie across the printer (whose "up" is -x): drop the thread
        # from their roof and floor so only the two side walls carry thread.
        body = body - box(h.xc - rb, h.xc + rb, h.y_boss - 1, -h.ti / 2 + 0.01, z - RELIEF_HALF, z + RELIEF_HALF)
        # A slim handle gives a pocket narrower than the screw: let the screw
        # run on into the pocket's side walls for the length of its travel.
        if rb > h.wi / 2:
            body = body - cyl_y(rb, -h.ti / 2 - 0.01, -h.ti / 2 + SCREW_TRAVEL + 1.0, h.xc, z)
    return body


def brush_screw(p: Params):
    """Thumbscrew for the brush holder (print pose: standing on its knob)."""
    return thumbscrew(holder_dims(p).screw_len, tip="flat", knob_r=KNOB_R)


def screw_pose(p: Params, which: int, handle_thickness: float | None = None):
    """Thumbscrew ``which`` (0 or 1) tightened onto a handle this thick."""
    h = holder_dims(p)
    t = p.brush.handle_thickness if handle_thickness is None else handle_thickness
    y_tip = h.y_wall - BARB - t  # screw tip touching the handle
    y_origin = y_tip - h.screw_len
    turn = threads.mate_angle(M12, y_origin - h.y_boss)
    return Pos(h.xc, y_origin, h.boss_z[which]) * TO_Y * Pos(0, 0, -THUMB_KNOB_T) * Rot(0, 0, turn)
