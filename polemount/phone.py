"""Phone cradle: a screw-driven edge clamp with two tilt lugs.

Frame used throughout this module (it is also the print pose of the frame):

* x  clamping direction; the fixed jaw's groove floor is at x = 0 and the
     phone lies in x > 0
* y  through the phone; the spine's front face is y = 0, the phone is at y > 0
* z  along the phone edge the jaws grip; the frame lies on the bed at z = 0

The jaws are V grooves, so they locate the phone by its edges whatever its
thickness and never press on the side buttons or the screen.  The cradle has
two lugs so the same part mounts either way round:

* the *landscape* lug continues the frame past the fixed jaw; the phone's
  long side sits level above the pole
* the *portrait* lug stands on the spine's upper edge, behind the phone
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from build123d import Pos, Rot

from . import threads
from .geom import reframe, box, cyl_z, hull_disc_segment, prism_xy, prism_yz, sketch_xy, sketch_yz, teardrop_x
from .joint import FLANGE, JOINT, THUMB_KNOB_T, teeth_facing_minus_x, thumbscrew, tooth_ring
from .params import Params
from .threads import M12

V_FLOOR = 5.0  # flat at the bottom of each V groove
LIP_EXTRA = 1.5  # how far the lips reach past the thickest phone's corners
LIP_FLAT = 1.5  # blunt end of each lip
SPINE_T = 12.0
FIXED_BACK = 10.0  # material behind the fixed jaw's groove
JAW_BODY = 10.0  # moving jaw, groove floor to back face
JAW_FRONT = 3.0  # wall between groove floor and the screw's flange
SKIRT_T = 3.5  # moving jaw's side skirts that wrap the spine
HOOK = 3.0  # chamfer on the spine's back corners that the skirts hook under
TOWER_T = 13.0
RELIEF_HALF = 3.6  # half width of the relief that lets the tower thread print
RIDGE_H = 0.5
RIDGE_T = 0.6
RIDGE_PITCH = 4.0


@dataclass(frozen=True)
class Cradle:
    """Derived dimensions of the cradle, in the frame described above."""

    jaw_w: float
    t_max: float
    lip: float  # groove depth
    y_v: float  # height of the groove centre line (and of the screw axis)
    y_top: float
    open_min: float  # groove floor to groove floor
    open_max: float
    x_gap0: float  # where the moving jaw is dropped on
    x_tower0: float
    x_tower1: float
    y_tower: float
    lug_l: tuple[float, float]  # landscape lug centre (x, y)
    x_pole_p: float  # portrait: where the pole axis crosses the spine
    lug_p: tuple[float, float]  # portrait lug centre (y, z)
    rib_p: float  # how far down the spine's back the portrait lug's rib starts
    screw_len: float

    @property
    def zc(self) -> float:
        return self.jaw_w / 2

    @property
    def x_hook0(self) -> float:
        """Where the spine's hooked back corners start."""
        return self.open_min - 1.0

    @property
    def x_test0(self) -> float:
        """Where fit_test_cradle is cut off: room for the whole jaw on the hooks."""
        return max(self.x_gap0 - JAW_BODY - self.lip - 5.0, self.x_hook0)

    def opening(self, width: float, thickness: float) -> float:
        """Groove-floor distance when clamping a phone of this size."""
        return width + max(thickness - V_FLOOR, 0.0)

    def phone_back_y(self, thickness: float) -> float:
        return self.y_v - thickness / 2


def cradle(p: Params) -> Cradle:
    j = JOINT
    ph = p.phone
    lip = (ph.thickness_max - V_FLOOR) / 2 + LIP_EXTRA
    y_v = V_FLOOR / 2 + lip + LIP_FLAT
    open_min = ph.width_min
    open_max = ph.width_max + (ph.thickness_max - V_FLOOR)
    x_gap0 = open_max + JAW_BODY + 0.5
    x_tower0 = x_gap0 + JAW_BODY + 1.0
    x_tower1 = x_tower0 + TOWER_T
    y_tower = y_v + threads.bore_radius(M12, p.fit.thread_clearance) + 4.5
    # Portrait lug: centred on the phone but never in the moving jaw's way.
    x_pole_p = min((open_min + open_max) / 4, open_min - 1.5 - j.lug_x1)
    # Far enough behind the spine front that the ear clears the thickest phone.
    y_p = -(j.ear_reach + 1.3 - (y_v - ph.thickness_max / 2))
    z_p = ph.jaw_width + j.clear_r
    # The lug leans back from the spine.  A rib down the spine's back face
    # carries it; the rib starts low enough that its slope prints unsupported.
    rib = 0.5
    while rib < ph.jaw_width - 4.0:
        dy, dz = -SPINE_T - y_p, j.clear_r + rib
        lean = math.degrees(math.atan2(dy, dz) + math.asin(min(1.0, j.lug_r / math.hypot(dy, dz))))
        if lean <= 43.0:
            break
        rib += 0.5
    screw_len = math.ceil(x_tower1 + 1.0 - (open_min + JAW_FRONT + FLANGE.flange_len + FLANGE.neck_len))
    return Cradle(
        jaw_w=ph.jaw_width,
        t_max=ph.thickness_max,
        lip=lip,
        y_v=y_v,
        y_top=2 * y_v,
        open_min=open_min,
        open_max=open_max,
        x_gap0=x_gap0,
        x_tower0=x_tower0,
        x_tower1=x_tower1,
        y_tower=y_tower,
        lug_l=(-FIXED_BACK - j.clear_r, 3.5),
        x_pole_p=x_pole_p,
        lug_p=(y_p, z_p),
        rib_p=rib,
        screw_len=screw_len,
    )


def _groove_ridges(c: Cradle, z0: float, z1: float, mirror: bool):
    """Thin grip ribs on both faces of a V groove (groove floor at x = 0)."""
    s = RIDGE_H * math.sqrt(2)
    lo, hi = c.y_v - V_FLOOR / 2, c.y_v + V_FLOOR / 2
    sign = -1.0 if mirror else 1.0
    lower = [(0, lo), (sign * c.lip, lo - c.lip), (sign * c.lip, lo - c.lip + s), (0, lo + s)]
    upper = [(0, hi), (sign * c.lip, hi + c.lip), (sign * c.lip, hi + c.lip - s), (0, hi - s)]
    ribs = []
    n = int((z1 - z0 - 2 * 2.0) // RIDGE_PITCH) + 1
    start = (z0 + z1) / 2 - (n - 1) * RIDGE_PITCH / 2
    for k in range(n):
        z = start + k * RIDGE_PITCH
        ribs.append(prism_xy(lower, z - RIDGE_T / 2, z + RIDGE_T / 2))
        ribs.append(prism_xy(upper, z - RIDGE_T / 2, z + RIDGE_T / 2))
    return ribs


def frame(p: Params):
    """Cradle frame: spine, fixed jaw, screw tower and both lugs (print pose)."""
    c = cradle(p)
    j = JOINT
    w = c.jaw_w
    lo, hi = c.y_v - V_FLOOR / 2, c.y_v + V_FLOOR / 2
    k = 2.5  # cosmetic corner chamfer
    outline = [
        (-FIXED_BACK, -SPINE_T),
        (c.x_tower1 - k, -SPINE_T),
        (c.x_tower1, -SPINE_T + k),
        (c.x_tower1, c.y_tower - k),
        (c.x_tower1 - k, c.y_tower),
        (c.x_tower0, c.y_tower),
        (c.x_tower0, 0),
        (c.lip, 0),
        (c.lip, lo - c.lip),
        (0, lo),
        (0, hi),
        (c.lip, hi + c.lip),
        (c.lip, c.y_top),
        (-FIXED_BACK, c.y_top),
    ]
    body = prism_xy(outline, 0, w)

    r_hole = M12.r_major + p.fit.hole_clearance
    if p.phone.lugs in ("both", "landscape"):
        # Landscape lug: the frame simply carries on past the fixed jaw.
        lx, ly = c.lug_l
        lug = sketch_xy(
            hull_disc_segment(lx, ly, j.lug_r, (-FIXED_BACK, -SPINE_T), (-FIXED_BACK, c.y_top)),
            0,
            j.plate_t,
        )
        body = body + lug
        z_pitch = j.plate_t + j.root
        body = body + [Pos(lx, ly, z_pitch) * t for t in tooth_ring(j, half_shift=True)]
        body = body - cyl_z(r_hole, -1, z_pitch + 2, lx, ly)

    if p.phone.lugs in ("both", "portrait"):
        # Portrait lug: stands on the spine's upper edge, behind the phone.
        py, pz = c.lug_p
        x0 = c.x_pole_p + j.lug_x0
        plug = sketch_yz(
            hull_disc_segment(py, pz, j.lug_r, (-SPINE_T, w - c.rib_p), (0, w - 0.5)), x0, x0 + j.plate_t
        )
        body = body + plug
        body = body + [Pos(c.x_pole_p + j.x_pitch, py, pz) * t for t in teeth_facing_minus_x(j)]
        body = body - teardrop_x(r_hole, x0 - 3, x0 + j.plate_t + 1, py, pz)

    # Chamfered back corners for the moving jaw's skirts to hook under, and
    # the gap where the jaw is dropped onto the spine.
    for zs, sgn in ((0.0, 1.0), (w, -1.0)):
        body = body - prism_yz(
            [(-SPINE_T - 1, zs - sgn), (-SPINE_T - 1, zs + sgn * (HOOK + 1)), (-SPINE_T + HOOK + 1, zs - sgn)],
            c.x_hook0,
            c.x_tower0,
        )
    g = HOOK + 2 * p.fit.slide_clearance
    body = body - box(c.x_gap0, c.x_tower0, -SPINE_T - 1, 0.0, -1, g)
    body = body - box(c.x_gap0, c.x_tower0, -SPINE_T - 1, 0.0, w - g, w + 1)

    # Threaded hole for the clamp screw, cut from the tower's outer face.
    to_x = lambda s: Pos(c.x_tower1, c.y_v, c.zc) * reframe(s, (0, 1, 0), (-1, 0, 0))
    cutter, ridge = threads.tap_tools(M12, TOWER_T, p.fit.thread_clearance)
    body = body - to_x(cutter) + to_x(ridge)
    # The hole axis is horizontal on the printer: drop the thread from the
    # roof and floor of the hole so only the two side walls carry thread.
    rb = threads.bore_radius(M12, p.fit.thread_clearance)
    body = body - box(
        c.x_tower0 - 1, c.x_tower1 + 1, c.y_v - RELIEF_HALF, c.y_v + RELIEF_HALF, c.zc - rb, c.zc + rb
    )

    # Tether hole: tie a cord from here to the phone case.
    body = body - cyl_z(2.5, -1, w + 1, c.x_tower0 + TOWER_T / 2, -SPINE_T / 2)

    if p.phone.grip_ridges:
        body = body + _groove_ridges(c, 0, w, mirror=False)
    return body


def fit_test_cradle(p: Params, frame_shape=None):
    """The screw end of the frame: tower, drop-in gap and a stub of spine.

    Printed the way the frame is, it tries the tower thread, the jaw sliding
    and hooking on the spine, and the jaw following the screw (with the real
    jaw and screw) before the whole frame is printed.  ``frame_shape`` is the
    already built frame, if there is one.
    """
    c = cradle(p)
    body = frame(p) if frame_shape is None else frame_shape
    return body & box(c.x_test0, c.x_tower1 + 1, -SPINE_T - 1, c.y_tower + 1, -1, c.jaw_w + 1)


def jaw_width_total(p: Params) -> float:
    return p.phone.jaw_width + 2 * (SKIRT_T + p.fit.slide_clearance)


def jaw(p: Params):
    """Moving jaw in the cradle frame, with its groove floor at x = 0.

    The groove opens toward -x (it faces the fixed jaw).  The two skirts wrap
    the spine and hook under its chamfered back corners, so the jaw can only
    leave the spine at the assembly gap next to the tower.
    """
    c = cradle(p)
    s = p.fit.slide_clearance
    w = c.jaw_w
    z0, z1 = -SKIRT_T - s, w + SKIRT_T + s
    lo, hi = c.y_v - V_FLOOR / 2, c.y_v + V_FLOOR / 2
    profile = [
        (JAW_BODY, s),
        (JAW_BODY, c.y_top),
        (-c.lip, c.y_top),
        (-c.lip, hi + c.lip),
        (0, hi),
        (0, lo),
        (-c.lip, lo - c.lip),
        (-c.lip, s),
    ]
    body = prism_xy(profile, z0, z1)
    # Skirts with hooks (cross-section in y, z; mirrored for the far side).
    d = s * math.sqrt(2)
    for zs, sgn in ((0.0, 1.0), (w, -1.0)):
        skirt = [
            (s + 0.01, zs - sgn * s),
            (-SPINE_T + HOOK - (d - s), zs - sgn * s),
            (-SPINE_T, zs + sgn * (HOOK - d)),
            (-SPINE_T, zs - sgn * (SKIRT_T + s)),
            (s + 0.01, zs - sgn * (SKIRT_T + s)),
        ]
        body = body + prism_yz(skirt, 0, JAW_BODY)

    # T slot for the screw's flange, open toward the spine so the jaw drops
    # straight onto the screw tip.
    f = FLANGE
    x_cav0, x_cav1 = JAW_FRONT, JAW_FRONT + f.flange_len + 0.6
    rf, rn = f.flange_r + 0.4, f.neck_r + 0.35
    body = body - box(x_cav0, x_cav1, -1, c.y_v + rf, c.zc - rf, c.zc + rf)
    body = body - box(x_cav1 - 0.01, JAW_BODY + 1, -1, c.y_v + rn, c.zc - rn, c.zc + rn)

    if p.phone.grip_ridges:
        body = body + _groove_ridges(c, z0, z1, mirror=True)
    return body


def clamp_screw(p: Params):
    """Thumbscrew that drives the moving jaw (print pose: standing on its knob)."""
    return thumbscrew(cradle(p).screw_len, tip="flange")


# ----------------------------------------------------------------------
# Poses inside the cradle frame
# ----------------------------------------------------------------------
def jaw_pose(opening: float):
    return Pos(opening, 0, 0)


def screw_pose(p: Params, opening: float):
    """Screw seated in the jaw's T slot and meshed with the tower thread."""
    from build123d import Plane

    c = cradle(p)
    f = FLANGE
    x_tip = opening + JAW_FRONT  # flange face pressing on the jaw
    x_origin = x_tip + f.flange_len + f.neck_len + c.screw_len  # thread origin
    turn = threads.mate_angle(M12, c.x_tower1 - x_origin)
    point_minus_x = Plane(origin=(0, 0, 0), x_dir=(0, 1, 0), z_dir=(-1, 0, 0)).location
    return Pos(x_origin, c.y_v, c.zc) * point_minus_x * Pos(0, 0, -THUMB_KNOB_T) * Rot(0, 0, turn)
