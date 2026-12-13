"""Pole base: a collet socket for the pole end, topped by the tilt-joint ear.

Frame: the tilt (bolt) axis is the X axis through the origin, the pole axis is
the Z axis, and the pole hangs down along -Z.

Clamping works like a cable gland.  The lower part of the socket is slit into
flexible fingers; a big printed nut screws up the outside of the socket and
its internal cone squeezes the finger tips onto the pole.  Every dimension is
derived from the pole diameter, so any pole from 10 to 60 mm gets the same
wall thickness, thread and finger proportions.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from build123d import Pos, Rot

from . import threads
from .geom import box, cyl_z, prism_xz, prism_yz, revolve_z
from .joint import JOINT, ear, lobed_disc
from .params import Params

CONE_DEG = 20.0  # half angle of the clamping cone
TIP_T = 1.2  # finger wall left at the very tip
THREAD_LEN = 16.0  # threaded length on the socket
NUT_THREAD_LEN = 13.0
NUT_GAP = 4.5  # nut-to-collar gap when the cone first touches the fingers
NUT_WALL = 4.5
SLOT_W = 2.4


@dataclass(frozen=True)
class Socket:
    """Derived dimensions of the pole socket (radii, then z stations)."""

    r_pole: float
    r_bore: float
    wall: float
    spec: threads.ThreadSpec
    finger_t: float
    finger_len: float
    cone_len: float
    collar_len: float
    r_neck: float
    n_slots: int
    z_flare: float
    z_neck_top: float
    z_thread_top: float
    z_thread_bot: float
    z_tip: float
    z_bore_top: float

    @property
    def r_root(self) -> float:
        return self.spec.r_minor

    @property
    def r_major(self) -> float:
        return self.spec.r_major

    @property
    def r_finger(self) -> float:
        return self.r_bore + self.finger_t

    @property
    def depth(self) -> float:
        """How far the pole goes in."""
        return self.z_bore_top - self.z_tip

    @property
    def height(self) -> float:
        """Overall height of the base, finger tips to ear top."""
        return JOINT.lug_r - self.z_tip


def socket(p: Params) -> Socket:
    d = p.pole.diameter
    r_bore = d / 2 + p.pole.clearance
    wall = max(4.0, 0.14 * d)
    spec = threads.collet_thread(r_bore + wall)
    finger_t = min(max(0.10 * d, 2.4), 3.2)
    finger_len = min(max(0.8 * d, 16.0), 30.0)
    cone_len = (finger_t - TIP_T) / math.tan(math.radians(CONE_DEG))
    depth = min(max(1.6 * d, 40.0), 64.0)
    collar_len = max(6.0, depth + 2.0 - finger_len - THREAD_LEN)
    # The neck never gets thinner than the joint needs, however thin the pole.
    r_neck = max(spec.r_major + 1.0, 16.0)
    z_flare = JOINT.ear_bottom
    z_neck_top = neck_top(r_neck)
    z_thread_top = z_neck_top - collar_len
    z_thread_bot = z_thread_top - THREAD_LEN
    z_tip = z_thread_bot - finger_len
    n_slots = int(min(max(round(2 * math.pi * r_bore / 13.0), 4), 12))
    return Socket(
        r_pole=d / 2,
        r_bore=r_bore,
        wall=wall,
        spec=spec,
        finger_t=finger_t,
        finger_len=finger_len,
        cone_len=cone_len,
        collar_len=collar_len,
        r_neck=r_neck,
        n_slots=n_slots,
        z_flare=z_flare,
        z_neck_top=z_neck_top,
        z_thread_top=z_thread_top,
        z_thread_bot=z_thread_bot,
        z_tip=z_tip,
        z_bore_top=z_neck_top - 2.0,
    )


def neck_top(r_neck: float) -> float:
    """Where a round neck of radius ``r_neck`` meets the flare under the ear."""
    return JOINT.ear_bottom - (r_neck - JOINT.ear_x1)


def ear_on_neck(p: Params, r_neck: float):
    """Ear plate plus the 45 degree flare that blends it into a round neck.

    Every base (this one, the painter's pole one) ends in this; the neck below
    ``neck_top(r_neck)`` is the caller's.
    """
    j = JOINT
    r = j.lug_r
    zf = j.ear_bottom
    z_neck_top = neck_top(r_neck)
    h = zf - z_neck_top
    big = r_neck + 5
    flare = (
        prism_xz(
            [(j.ear_x0, zf), (j.ear_x1, zf), (j.ear_x1 + h, zf - h), (j.ear_x0 - h, zf - h)],
            -big,
            big,
        )
        & prism_yz([(-r, zf), (r, zf), (r + h, zf - h), (-r - h, zf - h)], -big, big)
        & cyl_z(r_neck, z_neck_top, zf)
    )
    return ear(p.fit.hole_clearance, j) + flare


def pole_base(p: Params):
    """The base in its working pose (pole below, ear on top)."""
    s = socket(p)
    tan = math.tan(math.radians(CONE_DEG))
    step = s.r_neck - s.r_major
    body = revolve_z(
        [
            (0, s.z_neck_top),
            (s.r_neck, s.z_neck_top),
            (s.r_neck, s.z_thread_top + step),
            (s.r_major, s.z_thread_top),
            (s.r_root, s.z_thread_top),
            (s.r_root, s.z_thread_bot),
            (s.r_finger, s.z_thread_bot),
            (s.r_finger, s.z_tip + s.cone_len),
            (s.r_finger - s.cone_len * tan, s.z_tip),
            (0, s.z_tip),
        ]
    )
    body = body + Pos(0, 0, s.z_thread_bot) * threads.external_ridge(s.spec, THREAD_LEN)
    body = body + ear_on_neck(p, s.r_neck)
    # Bore, with a small lead-in so the pole finds its way.
    body = body - cyl_z(s.r_bore, s.z_tip - 1, s.z_bore_top)
    body = body - revolve_z(
        [(0, s.z_tip - 0.01), (s.r_bore + 0.6, s.z_tip - 0.01), (s.r_bore, s.z_tip + 0.6), (0, s.z_tip + 0.6)]
    )
    slot = box(s.r_bore - 1, s.r_major + 2, -SLOT_W / 2, SLOT_W / 2, s.z_tip - 1, s.z_thread_bot)
    step_deg = 360.0 / s.n_slots
    body = body - [Rot(0, 0, (k + 0.5) * step_deg) * slot for k in range(s.n_slots)]
    return body


def nut_radius(s: Socket, p: Params) -> float:
    """Outside radius of the collet nut (over its flutes)."""
    return s.r_major + p.fit.thread_clearance + NUT_WALL + 1.5


def nut_length(s: Socket, p: Params) -> float:
    return _nut_stations(s, p)[-1]


def _nut_stations(s: Socket, p: Params):
    """z stations of the nut bore, measured from its threaded (entry) face."""
    c = p.fit.thread_clearance
    tan = math.tan(math.radians(CONE_DEG))
    r_thread = s.r_major + c
    r_finger = s.r_finger + 0.4
    r_exit = s.r_bore + 0.15
    z_relief = NUT_THREAD_LEN + 4.0
    z_step = z_relief + (r_thread - r_finger)
    # Station where the nut cone meets the finger cone when the nut face is
    # NUT_GAP below the collar.
    z_cone = (THREAD_LEN + s.finger_len - s.cone_len) - 0.4 / tan - NUT_GAP
    if z_cone < z_step:
        raise ValueError("collet nut geometry does not close; check pole.diameter")
    z_cone_end = z_cone + (r_finger - r_exit) / tan
    z_end = z_cone_end + 1.5
    return r_thread, r_finger, r_exit, z_relief, z_step, z_cone, z_cone_end, z_end


def collet_nut(p: Params):
    """The clamping nut, in print pose: threaded face on the bed (z = 0)."""
    s = socket(p)
    c = p.fit.thread_clearance
    r_thread, r_finger, r_exit, z_relief, z_step, z_cone, z_cone_end, z_end = _nut_stations(s, p)
    r_out = nut_radius(s, p)
    flutes = max(8, 2 * round(r_out / 4))
    nut = lobed_disc(r_out, flutes, 1.5, 0, z_end)
    # 45 degree bevels top and bottom: nicer in the hand, no elephant foot.
    b = 1.5
    nut = nut & revolve_z(
        [(0, 0), (r_out - b, 0), (r_out, b), (r_out, z_end - b), (r_out - b, z_end), (0, z_end)]
    )
    nut = nut - revolve_z(
        [
            (0, -0.01),
            (r_thread + 1.0, -0.01),
            (r_thread, 1.0),
            (r_thread, z_relief),
            (r_finger, z_step),
            (r_finger, z_cone),
            (r_exit, z_cone_end),
            (r_exit, z_end + 0.01),
            (0, z_end + 0.01),
        ]
    )
    nut = nut + threads.internal_ridge(s.spec, NUT_THREAD_LEN, c)
    return nut


def nut_pose(p: Params):
    """Location that moves the print-pose nut onto the base, cone just touching."""
    s = socket(p)
    z_face = s.z_thread_top - NUT_GAP
    turn = threads.mate_angle(s.spec, z_face - s.z_thread_bot)
    return Rot(0, 0, turn) * Pos(0, 0, z_face) * Rot(180, 0, 0)
