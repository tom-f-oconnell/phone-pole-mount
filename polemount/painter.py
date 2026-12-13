"""Painter's pole base: the tilt-joint ear on a socket that screws onto the
threaded tip of a painter's extension pole.

Frame: the base frame of ``base.py`` (tilt axis X through the origin, pole
axis Z, the pole below).

US painter's poles, and the threaded handles of roller frames, share one
thread: 3/4"-5 Acme, 19.05 mm across the crests, 5.08 mm pitch, 29 degree
thread angle.  An Acme flank is only 14.5 degrees off the horizontal, which a
printer cannot lay over thin air, so the socket's thread is lopsided: the
flank that carries the load copies the Acme flank, and the other one is 45
degrees.  The loaded flank is the one facing the mouth (the pole pushes the
mount up, and the mount's weight rests on it), and the base prints upside
down, mouth up, so that flank faces up and only the 45 degree one overhangs.
The price is depth: the socket's thread reaches about a quarter pitch into
the tip's, not the full half pitch.

A thumbscrew (a ``brush_screw``) through the side of the socket pinches the
tip's thread once the mount is screwed home, so that scrubbing back and forth
cannot work it loose.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from bd_warehouse.thread import Thread
from build123d import Plane, Pos, Rot

from . import threads
from .base import ear_on_neck, neck_top
from .brush import holder_dims
from .geom import box, cyl_z, revolve_z, teardrop_x
from .joint import THUMB_KNOB_T, lobed_disc
from .params import Params
from .threads import M12

FLANK = math.tan(math.radians(14.5))  # Acme flank, axial per radial
CREST = 0.3707  # Acme crest (and root) flat, in pitches
ENGAGE = 0.24  # how far the socket thread reaches into the tip's, in pitches
MIN_CREST = 0.6  # narrowest flat on the socket thread's crest
THREAD_LEN = 25.0  # threaded depth of the socket
STUD_LEN = 22.0  # threaded length of the stand-in pole tip in the pictures
LOCK_Z = 10.0  # lock screw axis above the mouth
LOCK_BOSS_R = 10.5
LOCK_SHOW = 5.0  # lock screw knob to boss face, with the screw on the tip
RELIEF_HALF = 3.6  # as for the phone tower: no thread in the roof of the hole
TEST_TURNS = 2.5  # thread length of the fit test ring, in pitches


@dataclass(frozen=True)
class Socket:
    """Derived dimensions of the threaded socket (radii, then z stations)."""

    pitch: float
    clearance: float
    r_tip: float  # crest radius of the pole tip's thread
    r_major: float  # socket thread root: the tip's crest plus the clearance
    r_minor: float  # socket thread crest
    r_out: float
    r_face: float  # lock screw boss face, from the pole axis
    z_mouth: float
    z_top: float  # closed end of the socket
    z_lock: float

    @property
    def depth(self) -> float:
        """How far the tip's thread reaches into the socket's."""
        return self.r_tip - self.r_minor

    @property
    def crest(self) -> float:
        """Flat on the socket thread's crest."""
        return self.pitch * (1 - CREST) - 2 * self.clearance - (1 + FLANK) * self.depth

    @property
    def height(self) -> float:
        """Overall height of the base, mouth to ear top."""
        from .joint import JOINT

        return JOINT.lug_r - self.z_mouth


def socket(p: Params) -> Socket:
    t = p.painter
    P, c = t.thread_pitch, t.clearance
    r_tip = t.thread_diameter / 2
    # As deep as the pitch allows while the crest keeps a printable flat.
    depth = min(ENGAGE * P, (P * (1 - CREST) - 2 * c - MIN_CREST) / (1 + FLANK))
    if depth < 0.5:
        raise ValueError(
            f"a painter thread of {P:g} mm pitch leaves no room for a printed thread "
            f"with painter.clearance = {c:g}; lower the clearance"
        )
    r_major = r_tip + c
    r_out = max(16.0, r_major + 6.0)
    z_top = neck_top(r_out) - 2.0
    z_mouth = z_top - THREAD_LEN
    screw_len = holder_dims(p).screw_len
    return Socket(
        pitch=P,
        clearance=c,
        r_tip=r_tip,
        r_major=r_major,
        r_minor=r_tip - depth,
        r_out=r_out,
        r_face=r_tip + screw_len - LOCK_SHOW,
        z_mouth=z_mouth,
        z_top=z_top,
        z_lock=z_mouth + LOCK_Z,
    )


def _origin(s: Socket) -> float:
    """z where both the socket's and the tip's threads are phased from.

    A tip ridge is centred on this plus half a pitch (and every pitch from
    there); the socket ridge sits in the gap between two of them.
    """
    return s.z_mouth


def _phased(thread, s: Socket, z0: float, centre: float):
    """``thread`` (built from z = 0) moved to start at ``z0``, and turned so
    that its ridge is centred on ``centre`` (and every pitch from there).

    The ridges are turned into place rather than slid along the axis: a
    ridge that sticks out of the part it is fused into makes the fuse fail.
    """
    P = s.pitch
    dz = (centre - (z0 + P / 2)) % P
    return Rot(0, 0, -360.0 * dz / P) * Pos(0, 0, z0) * thread


def socket_ridge(s: Socket, z0: float, z1: float):
    """The socket's helical ridge from ``z0`` to ``z1``, to fuse into the bore.

    In the axial section, the ridge's lower face (toward the mouth) copies
    the tip's Acme flank with ``clearance`` to spare; its upper face is 45
    degrees and clears the next tip ridge by the same.
    """
    P, c = s.pitch, s.clearance
    h = s.r_major - s.r_minor
    ridge = Thread(
        apex_radius=s.r_minor,
        apex_width=s.crest,
        root_radius=s.r_major,
        root_width=P * (1 - CREST) - (1 - FLANK) * c,
        pitch=P,
        length=z1 - z0 - 0.1,
        apex_offset=-(1 - FLANK) * h / 2,
        end_finishes=("fade", "fade"),
    )
    return _phased(ridge, s, z0 + 0.05, _origin(s) + P + (1 - FLANK) * c / 2)


def tip_thread(s: Socket, z0: float, z1: float):
    """A pole tip's thread (basic 3/4"-5 Acme) from ``z0`` to ``z1``, meshed with the socket."""
    P = s.pitch
    ridge = Thread(
        apex_radius=s.r_tip,
        apex_width=CREST * P,
        root_radius=s.r_tip - P / 2,
        root_width=(1 - CREST) * P,
        pitch=P,
        length=z1 - z0 - 0.1,
        end_finishes=("fade", "fade"),
    )
    core = cyl_z(s.r_tip - P / 2 + 0.01, z0, z1)
    return core + _phased(ridge, s, z0 + 0.05, _origin(s) + P / 2)


def _to_x():
    """Location that lays a +Z modelled screw or tap along +X."""
    return Plane(origin=(0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)).location


def painter_base(p: Params):
    """The base in its working pose (pole below, ear on top)."""
    s = socket(p)
    body = ear_on_neck(p, s.r_out) + cyl_z(s.r_out, s.z_mouth, neck_top(s.r_out))
    body = body - revolve_z(
        [(s.r_out - 1.0, s.z_mouth - 0.01), (s.r_out + 0.01, s.z_mouth - 0.01), (s.r_out + 0.01, s.z_mouth + 1.0)]
    )
    # Boss for the lock screw, on the bolt head's side.  Its underside on the
    # printer (toward +z here) comes to a 45 degree ridge.
    boss = teardrop_x(LOCK_BOSS_R, -s.r_face, -(s.r_out - 2.0), 0, s.z_lock, peak=1.0)
    body = body + (boss & box(-s.r_face - 1, 0, -LOCK_BOSS_R - 1, LOCK_BOSS_R + 1, s.z_mouth, s.z_lock + 20))
    c = p.fit.thread_clearance
    rb = threads.bore_radius(M12, c)
    cutter, ridge = threads.tap_tools(M12, s.r_face - s.r_major - 0.5, c)
    at = Pos(-s.r_face, 0, s.z_lock) * _to_x()
    body = body - at * cutter + at * ridge
    # The socket, its thread, and the lock screw's way through that thread.
    body = body - cyl_z(s.r_major, s.z_mouth - 1, s.z_top)
    body = body + socket_ridge(s, s.z_mouth, s.z_top)
    body = body - teardrop_x(rb, -(s.r_major + 1.0), 0, 0, s.z_lock, peak=-1.0)
    # The lock screw's hole lies across the printer: no thread in its roof or
    # floor, as in the phone tower.
    body = body - box(-s.r_face - 1, -s.r_minor, -RELIEF_HALF, RELIEF_HALF, s.z_lock - rb, s.z_lock + rb)
    return body - revolve_z(
        [(0, s.z_mouth - 0.01), (s.r_major + 1.2, s.z_mouth - 0.01), (s.r_major, s.z_mouth + 1.2), (0, s.z_mouth + 1.2)]
    )


def fit_test_painter(p: Params):
    """A short ring with the socket's thread, to try on the pole before the base.

    Modelled like the base (mouth down) and printed the same way up, so its
    thread comes out as the base's does.  The fluted outside is for grip.
    """
    s = socket(p)
    z1 = s.z_mouth + TEST_TURNS * s.pitch
    r = s.r_major + 4.0
    body = lobed_disc(r, max(8, 2 * round(r / 4)), 1.5, s.z_mouth, z1)
    body = body & revolve_z(
        [(0, s.z_mouth), (r - 1, s.z_mouth), (r, s.z_mouth + 1), (r, z1 - 1), (r - 1, z1), (0, z1)]
    )
    body = body - cyl_z(s.r_major, s.z_mouth - 1, z1 + 1)
    body = body + socket_ridge(s, s.z_mouth, z1)
    return body - revolve_z(
        [(0, s.z_mouth - 0.01), (s.r_major + 1.2, s.z_mouth - 0.01), (s.r_major, s.z_mouth + 1.2), (0, s.z_mouth + 1.2)]
    )


def lock_pose(p: Params, gap: float = 0.1):
    """The lock screw (a brush_screw) turned in until ``gap`` off the tip's crests."""
    s = socket(p)
    x_tip = -(s.r_tip + gap)
    x_origin = x_tip - holder_dims(p).screw_len  # thread origin
    turn = threads.mate_angle(M12, x_origin - (-s.r_face))
    return Pos(x_origin, 0, s.z_lock) * _to_x() * Pos(0, 0, -THUMB_KNOB_T) * Rot(0, 0, turn)


def tip_stand_in(p: Params, pole_length: float):
    """The end of a painter's pole, screwed home: threaded stud, shoulder, tube.

    The stud and tube sizes are typical, not standard; only the thread is.
    """
    s = socket(p)
    stud = tip_thread(s, s.z_mouth, s.z_mouth + STUD_LEN)
    shoulder = cyl_z(s.r_tip + 3.5, s.z_mouth - 12.0, s.z_mouth)
    out = stud + shoulder
    if pole_length > 0:
        out = out + cyl_z(s.r_tip + 3.0, s.z_mouth - 12.0 - pole_length, s.z_mouth - 11.0)
    return out

