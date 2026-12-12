"""Brush holder: a sleeve for the brush handle on a tilt lug.

Frame: the base frame (tilt axis = X through the origin) with the holder
upright, i.e. the brush handle points along +Z and its bristles face +Y or -Y.

The handle slides into a closed-bottom sleeve.  Scrubbing loads go straight
into the sleeve's two wide walls; the two thumbscrews only pinch the handle
sideways against a row of barbs so it cannot work its way out.
"""

from __future__ import annotations

from dataclasses import dataclass

from build123d import Plane, Pos, Rot

from . import threads
from .geom import box, cyl_x, cyl_z, hull_disc_segment, prism_xy, prism_xz, sketch_yz
from .joint import JOINT, THUMB_KNOB_T, teeth_facing_minus_x, thumbscrew
from .params import Params
from .threads import M12

WALL = 4.0
FLOOR = 8.0
BOSS_H = 6.0
SCREW_TRAVEL = 10.0  # the screws reach handles this much narrower than the sleeve
BARB = 0.6
KNOB_R = 12.0  # smaller knobs so the two screws can sit close together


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
    x_boss: float
    boss_z: tuple[float, float]
    screw_len: float

    @property
    def thread_len(self) -> float:
        return BOSS_H + WALL

    @property
    def x_wall(self) -> float:
        """Inner face the screws press the handle against."""
        return self.x1 - WALL


def holder_dims(p: Params) -> Holder:
    j = JOINT
    b = p.brush
    wi, ti = b.handle_width + 1.0, b.handle_thickness + 1.0
    x1 = j.lug_x1
    x0 = x1 - (wi + 2 * WALL)
    # The sleeve is never narrower than a thumbscrew boss needs.
    r_min = threads.bore_radius(M12, p.fit.thread_clearance) + 2.6
    yh = max(ti / 2 + WALL, r_min)
    z0 = j.clear_r
    z_floor = z0 + FLOOR
    boss_r = min(10.5, yh)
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
        x_boss=x0 - BOSS_H,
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
    body = body + [cyl_x(h.boss_r, h.x_boss, h.x0 + 0.5, 0, z) for z in h.boss_z]
    body = body + [Pos(j.x_pitch, 0, 0) * t for t in teeth_facing_minus_x(j)]
    body = body - cyl_x(M12.r_major + p.fit.hole_clearance, j.lug_x0 - 3, j.lug_x1 + 1)

    # Pocket for the handle, with a funnel at the mouth.
    body = body - box(h.x0 + WALL, h.x_wall, -h.ti / 2, h.ti / 2, h.z_floor, h.z1 + 1)
    m = 1.5
    body = body - prism_xz(
        [
            (h.x0 + WALL - m, h.z1 + 0.01),
            (h.x_wall + m, h.z1 + 0.01),
            (h.x_wall, h.z1 - m),
            (h.x0 + WALL, h.z1 - m),
        ],
        -h.ti / 2,
        h.ti / 2,
    )
    # Barbs on the wall the screws push the handle against.
    xw = h.x_wall
    n = max(3, int(p.brush.grip_length // 12))
    for k in range(n):
        z = h.z_floor + (k + 1) * p.brush.grip_length / (n + 1)
        body = body + prism_xz([(xw + 0.01, z + 2.0), (xw - BARB, z), (xw + 0.01, z)], -h.ti / 2, h.ti / 2)
    # Hole in the floor: chalk dust falls out, and a stuck handle can be poked out.
    xc = (h.x0 + WALL + xw) / 2
    r, k = 2.5, 2.5 / 2**0.5
    body = body - cyl_z(r, h.z0 - 1, h.z_floor + 1, xc, 0)
    # (peaked toward -x, which is "up" when the holder is printed)
    body = body - prism_xy([(xc - k, k), (xc - r * 2**0.5, 0), (xc - k, -k)], h.z0 - 1, h.z_floor + 1)

    # Threaded bosses for the two thumbscrews.
    cutter, ridge = threads.tap_tools(M12, h.thread_len, p.fit.thread_clearance)
    to_x = Plane(origin=(0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)).location
    rb = threads.bore_radius(M12, p.fit.thread_clearance)
    for z in h.boss_z:
        at = Pos(h.x_boss, 0, z) * to_x
        body = body - at * cutter + at * ridge
        # A slim handle gives a pocket narrower than the screw: let the screw
        # run on into the pocket's side walls for the length of its travel.
        if rb > h.ti / 2:
            body = body - cyl_x(rb, h.x0 + WALL - 0.01, h.x0 + WALL + SCREW_TRAVEL + 1.0, 0, z)
    return body


def brush_screw(p: Params):
    """Thumbscrew for the brush holder (print pose: standing on its knob)."""
    return thumbscrew(holder_dims(p).screw_len, tip="flat", knob_r=KNOB_R)


def screw_pose(p: Params, which: int, handle_width: float | None = None):
    """Thumbscrew ``which`` (0 or 1) tightened onto a handle of this width."""
    h = holder_dims(p)
    w = p.brush.handle_width if handle_width is None else handle_width
    x_tip = h.x_wall - BARB - w  # screw tip touching the handle
    x_origin = x_tip - h.screw_len
    turn = threads.mate_angle(M12, x_origin - h.x_boss)
    to_x = Plane(origin=(0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)).location
    return Pos(x_origin, 0, h.boss_z[which]) * to_x * Pos(0, 0, -THUMB_KNOB_T) * Rot(0, 0, turn)
