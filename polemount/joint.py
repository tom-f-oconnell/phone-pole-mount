"""The toothed tilt joint shared by every head, its printed fasteners, and
the test pieces that try it out before the big parts are printed.

The pole base ends in an *ear*; each head (phone cradle, brush holder) has a
*lug*.  Their mating faces carry a ring of 24 radial teeth, so the head locks
positively every 15 degrees; one printed bolt and knob hold them together.

Tooth geometry: the tooth surface is ``z = a * r * tri(theta)`` (a triangle
wave around the ring whose height grows with radius).  Every flank is then a
flat plane through the ring centre at exactly 45 degrees, and a ring meshes
exactly with a mirrored copy of itself turned by half a tooth.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from build123d import Face, Pos, Rot, Shell, Solid, Vector, Wire

from . import threads
from .geom import (
    box,
    cyl_x,
    cyl_z,
    hull_disc_segment,
    prism_xy,
    prism_xz,
    prism_yz,
    reframe,
    revolve_z,
    sketch_yz,
    teardrop_x,
)
from .threads import M12


@dataclass(frozen=True)
class Joint:
    n_teeth: int = 24
    r_tooth_in: float = 10.0
    r_tooth_out: float = 17.5
    crest: float = 0.85  # tooth tip above the pitch plane
    root: float = 1.05  # tooth floor below the pitch plane (0.2 tip clearance)
    lug_r: float = 18.0  # outline radius of ear and lug around the bolt
    plate_t: float = 12.0  # thickness of ear and lug (without teeth)
    ear_chamfer: float = 7.0  # corner chamfer of the (square-topped) ear
    clear_r: float = 22.5  # heads stay outside this radius so they can swing
    x_pitch: float = 6.0  # where the tooth pitch plane sits along the tilt axis
    head_w: float = 24.0  # bolt head (a flat bar, so the bolt prints lying down)
    head_t: float = 10.0
    head_h: float = 5.0
    knob_r: float = 17.0
    knob_t: float = 12.0

    @property
    def step_deg(self) -> float:
        return 360.0 / self.n_teeth

    @property
    def ear_reach(self) -> float:
        """Furthest the ear gets from the tilt axis (its chamfered corners)."""
        return math.hypot(self.lug_r, self.lug_r - self.ear_chamfer)

    @property
    def ear_bottom(self) -> float:
        """Lowest point of the ear plate; the base flares into its neck below."""
        return -(self.lug_r + 1.5)

    # Positions along the tilt axis (base frame, x = 0 on the pole axis).
    @property
    def ear_x0(self) -> float:
        return self.x_pitch - self.root - self.plate_t

    @property
    def ear_x1(self) -> float:
        return self.x_pitch - self.root

    @property
    def lug_x0(self) -> float:
        return self.x_pitch + self.root

    @property
    def lug_x1(self) -> float:
        return self.x_pitch + self.root + self.plate_t

    @property
    def bolt_length(self) -> float:
        """Threaded length: through ear and lug, through the knob, plus 2."""
        return (self.lug_x1 + self.knob_t + 2.0) - (self.ear_x0 + self.head_h)


JOINT = Joint()


def tooth_ring(j: Joint = JOINT, half_shift: bool = False):
    """Teeth facing +Z with the pitch plane at z = 0, as a list of solids.

    The teeth occupy z in [-root, crest]; the host part must supply solid
    material up to z = -root.  ``half_shift`` turns the ring by half a tooth,
    which is what the mating part needs.
    """
    n = j.n_teeth
    phi = math.pi / n
    a = math.pi / (2 * n)  # 45 degree flanks
    deep = j.root + 1.0

    def section(x: float):
        w = x * math.tan(phi)
        zr = -a * x / math.cos(phi)
        return [(x, 0, a * x), (x, w, zr), (x, w, -deep), (x, -w, -deep), (x, -w, zr)]

    def face(pts) -> Face:
        return Face(Wire.make_polygon([Vector(*q) for q in pts], close=True))

    # One tooth as a wedge with truly flat faces (a loft would give spline
    # surfaces, which mesh with hairline cracks against the cone below).
    inner = section(j.r_tooth_in * math.cos(phi) - 1.0)
    outer = section(j.r_tooth_out + 1.0)
    faces = [face(inner[::-1]), face(outer)]
    for i in range(5):
        k = (i + 1) % 5
        faces.append(face([inner[i], inner[k], outer[k], outer[i]]))
    wedge = Solid(Shell(faces))
    # The ends of the teeth slope at 45 degrees too, so a ring printed on a
    # vertical face (the ear, the portrait lug) has no ledges at all.  The
    # ends are flat facets, one per tooth, which keeps every face planar.
    h = j.crest + j.root
    r_out = j.r_tooth_out * math.cos(phi)
    band = prism_xz(
        [(j.r_tooth_in, -j.root), (r_out, -j.root), (r_out - h, j.crest), (j.r_tooth_in + h, j.crest)],
        -j.r_tooth_out,
        j.r_tooth_out,
    )
    tooth = wedge & band
    start = j.step_deg / 2 if half_shift else 0.0
    return [Rot(0, 0, start + k * j.step_deg) * tooth for k in range(n)]


def teeth_facing_plus_x(j: Joint = JOINT, half_shift: bool = False):
    """Tooth ring around the X axis facing +X, pitch plane at x = 0."""
    return [reframe(t, (0, 1, 0), (1, 0, 0)) for t in tooth_ring(j, half_shift)]


def teeth_facing_minus_x(j: Joint = JOINT, half_shift: bool = True):
    """Tooth ring around the X axis facing -X, pitch plane at x = 0."""
    return [reframe(t, (0, 1, 0), (-1, 0, 0)) for t in tooth_ring(j, half_shift)]


def ear(hole_clearance: float, j: Joint = JOINT):
    """The pole base's ear plate, down to ``j.ear_bottom`` (base frame).

    Teeth facing the head, the bolt hole, and the pocket that stops the flat
    bolt head from turning.
    """
    r, top = j.lug_r, j.lug_r  # half width and height above the axis
    ch = j.ear_chamfer
    zb = j.ear_bottom
    plate = prism_yz(
        [(-r + ch, top), (r - ch, top), (r, top - ch), (r, zb), (-r, zb), (-r, top - ch)],
        j.ear_x0,
        j.ear_x1,
    )
    body = plate + [Pos(j.x_pitch, 0, 0) * t for t in teeth_facing_plus_x(j)]
    # (The base prints upside down, so the hole's printed roof is toward -Z.)
    body = body - teardrop_x(M12.r_major + hole_clearance, j.ear_x0 - 1, j.ear_x1 + 3, peak=-1.0)
    k = 0.25
    return body - box(
        j.ear_x0 - 1,
        j.ear_x0 + j.head_h,
        -j.head_t / 2 - k,
        j.head_t / 2 + k,
        -j.head_w / 2 - k,
        j.head_w / 2 + k,
    )


# ----------------------------------------------------------------------
# Fasteners.  Each is modelled with its axis on +Z.
# ----------------------------------------------------------------------
def lobed_disc(r_outer: float, lobes: int, depth: float, z0: float, z1: float):
    """A knob outline: a circle with ``lobes`` finger scallops."""
    n = 24 * lobes
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        r = r_outer - depth * (1 - math.cos(lobes * t)) / 2
        pts.append((r * math.cos(t), r * math.sin(t)))
    return prism_xy(pts, z0, z1)


def tilt_bolt(j: Joint = JOINT):
    """Flat-sided bolt for the tilt joint.

    Local frame: head at z in [0, head_h], thread from there upward.  The two
    flats are normal to Y, so the bolt lies on the bed with its fibres running
    along its length, which is the strong way round for a part in tension.
    """
    head = box(-j.head_w / 2, j.head_w / 2, -j.head_t / 2, j.head_t / 2, 0, j.head_h)
    shank = Pos(0, 0, j.head_h) * threads.external(M12, j.bolt_length)
    shank = threads.side_flats(shank, j.head_t, j.head_h, j.head_h + j.bolt_length + 1)
    return head + shank


def tilt_knob(clearance: float, j: Joint = JOINT):
    """Knob (nut) for the tilt bolt; thread origin at z = 0."""
    body = lobed_disc(j.knob_r, 6, 2.5, 0, j.knob_t)
    return threads.tapped(body, M12, 0, j.knob_t, clearance, entry_chamfer=1.0)


THUMB_KNOB_R = 14.0
THUMB_KNOB_T = 9.0


def thumbscrew(length: float, tip: str = "flat", knob_r: float = THUMB_KNOB_R):
    """Thumbscrew printed standing on its knob.

    ``tip='flat'`` ends in a blunt pad that presses on the brush handle.
    ``tip='flange'`` ends in a neck and a small mushroom that the phone jaw
    hooks onto, so the jaw follows the screw in both directions.
    Thread origin is at z = THUMB_KNOB_T.
    """
    z = THUMB_KNOB_T
    knob = lobed_disc(knob_r, 8, 2.0, 0, z)
    out = knob + Pos(0, 0, z) * threads.external(M12, length, lead_in=0.6)
    z += length
    if tip == "flat":
        return out
    if tip != "flange":
        raise ValueError(tip)
    f = FLANGE
    out = out + cyl_z(f.neck_r, z - 0.5, z + f.neck_len)
    z += f.neck_len
    # 45 degree underside so the flange prints without support.
    cone = f.flange_r - f.neck_r
    out = out + revolve_z(
        [(0, z - 0.01), (f.neck_r, z - 0.01), (f.flange_r, z + cone), (f.flange_r, z + f.flange_len), (0, z + f.flange_len)]
    )
    return out


def fit_test_nut(clearance: float):
    """A small tapped block: print it with one brush screw to test the fit.

    If the screw binds, raise ``fit.thread_clearance``; if it rattles, lower
    it.  Ten minutes of printing that saves reprinting the big parts.
    """
    body = box(-11, 11, -11, 11, 0, 10)
    return threads.tapped(body, M12, 0, 10, clearance)


def fit_test_ear(hole_clearance: float, j: Joint = JOINT):
    """The pole base's ear on its own, to try the joint before the pole is known.

    It prints the way the base does (standing on the ear's top edge), so its
    teeth, hole and pocket come out as they will on the base.
    """
    return ear(hole_clearance, j)


TEST_LEVER = 36.0  # how far the test lug's lever reaches from the tilt axis


def fit_test_lug(hole_clearance: float, j: Joint = JOINT):
    """A head's lug with a short lever, to go on ``fit_test_ear`` (base frame).

    Plate, teeth and hole are those of the brush holder's and the landscape
    lug, and it prints the same way (teeth up).  The lever gives some purchase
    for checking that the teeth hold with the knob tight.
    """
    outline = hull_disc_segment(0, 0, j.lug_r, (-6.0, TEST_LEVER), (6.0, TEST_LEVER))
    body = sketch_yz(outline, j.lug_x0, j.lug_x1)
    body = body + [Pos(j.x_pitch, 0, 0) * t for t in teeth_facing_minus_x(j)]
    return body - cyl_x(M12.r_major + hole_clearance, j.lug_x0 - 3, j.lug_x1 + 1)


@dataclass(frozen=True)
class Flange:
    neck_r: float = 3.0
    neck_len: float = 4.2
    flange_r: float = 4.5  # must pass through the M12 thread (minor r 4.8)
    flange_len: float = 3.0


FLANGE = Flange()
