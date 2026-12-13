"""Everything put together, in the base frame, for pictures and checks.

Nothing here changes a printed part; it only places the parts (and stand-ins
for the pole, phone and brush) the way they sit in use.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache

from build123d import Axis, Plane, Pos, Rot, fillet

from . import base, brush, joint, phone, threads
from .geom import box, cyl_y, cyl_z
from .joint import JOINT
from .params import Params
from .threads import M12


@dataclass
class Placed:
    name: str
    shape: object
    color: str
    printed: bool = True  # False for the pole / phone / brush stand-ins


# Building a part takes seconds, placing it takes none, so every part is built
# once per parameter set and then only moved around.
@lru_cache(maxsize=64)
def _built(name: str, key: str):
    p = _params_from_key(key)
    makers = {
        "pole_base": lambda: base.pole_base(p),
        "collet_nut": lambda: base.collet_nut(p),
        "tilt_bolt": lambda: joint.tilt_bolt(JOINT),
        "tilt_knob": lambda: joint.tilt_knob(p.fit.thread_clearance, JOINT),
        "phone_frame": lambda: phone.frame(p),
        "phone_jaw": lambda: phone.jaw(p),
        "phone_screw": lambda: phone.clamp_screw(p),
        "brush_holder": lambda: brush.holder(p),
        "brush_screw": lambda: brush.brush_screw(p),
        "fit_test_nut": lambda: joint.fit_test_nut(p.fit.thread_clearance),
        "fit_test_cradle": lambda: phone.fit_test_cradle(p, part(p, "phone_frame")),
        "fit_test_ear": lambda: joint.fit_test_ear(p.fit.hole_clearance, JOINT),
        "fit_test_lug": lambda: joint.fit_test_lug(p.fit.hole_clearance, JOINT),
    }
    return makers[name]()


def _params_from_key(key: str) -> Params:
    p = Params()
    for section, values in json.loads(key).items():
        for k, v in values.items():
            setattr(getattr(p, section), k, v)
    return p


def part(p: Params, name: str):
    """A printed part in the frame its module models it in (cached).

    Values that do not change a part are left out of the cache key: [preview]
    and [printer] for every part, [pole] for all but the pole clamp.  So the
    checks that move the preview phone, or try another pole, reuse the rest.
    """
    values = p.as_dict()
    del values["preview"], values["printer"]
    if name not in POLE_PARTS:
        del values["pole"]
    return _built(name, json.dumps(values, sort_keys=True))


PART_NAMES = (
    "pole_base",
    "collet_nut",
    "tilt_bolt",
    "tilt_knob",
    "phone_frame",
    "phone_jaw",
    "phone_screw",
    "brush_holder",
    "brush_screw",
    "fit_test_nut",
    "fit_test_cradle",
    "fit_test_ear",
    "fit_test_lug",
)

#: The only parts that depend on the pole.
POLE_PARTS = ("pole_base", "collet_nut")

#: Small prints that try the fits before the big parts; not part of the kit.
TEST_PIECES = ("fit_test_nut", "fit_test_cradle", "fit_test_ear", "fit_test_lug")
KIT_PARTS = tuple(n for n in PART_NAMES if n not in TEST_PIECES)


def _axis_x():
    """Location that lays a +Z modelled fastener along +X."""
    return Plane(origin=(0, 0, 0), x_dir=(0, 0, 1), z_dir=(1, 0, 0)).location


def joint_fasteners(p: Params) -> list[Placed]:
    """Tilt bolt and knob, tightened on the ear and a head's lug."""
    j = JOINT
    x_bolt = j.ear_x0 + j.head_h  # bolt thread origin
    knob_turn = threads.mate_angle(M12, j.lug_x1 - x_bolt)
    return [
        Placed("tilt_bolt", Pos(j.ear_x0, 0, 0) * _axis_x() * part(p, "tilt_bolt"), "bolt"),
        Placed(
            "tilt_knob",
            Pos(j.lug_x1, 0, 0) * _axis_x() * Rot(0, 0, knob_turn) * part(p, "tilt_knob"),
            "knob",
        ),
    ]


def base_group(p: Params, pole_length: float = 260.0) -> list[Placed]:
    s = base.socket(p)
    out = [
        Placed("pole_base", part(p, "pole_base"), "base"),
        Placed("collet_nut", base.nut_pose(p) * part(p, "collet_nut"), "nut"),
    ] + joint_fasteners(p)
    if pole_length > 0:
        out.append(Placed("pole", cyl_z(s.r_pole, s.z_bore_top - pole_length, s.z_bore_top), "pole", False))
    return out


# ----------------------------------------------------------------------
def cradle_to_base(p: Params, orientation: str):
    """Location taking the cradle frame to the base frame (tilt 0)."""
    c = phone.cradle(p)
    j = JOINT
    if orientation == "landscape":
        lx, ly = c.lug_l
        turn = Plane(origin=(0, 0, 0), x_dir=(0, 0, 1), z_dir=(-1, 0, 0)).location
        return Pos(j.lug_x1, -ly, -lx) * turn
    if orientation == "portrait":
        py, pz = c.lug_p
        turn = Plane(origin=(0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, 0, -1)).location
        return Pos(-c.x_pole_p, py, pz) * turn
    raise ValueError(f"orientation must be 'landscape' or 'portrait', not {orientation!r}")


def orientations(p: Params) -> tuple[str, ...]:
    """Phone orientations the cradle supports with its configured lugs."""
    return ("landscape", "portrait") if p.phone.lugs == "both" else (p.phone.lugs,)


def phone_dummy(p: Params, orientation: str):
    """(phone solid, lens point, lens direction) in the cradle frame."""
    c = phone.cradle(p)
    v = p.preview
    w, h, t = v.phone_width, v.phone_height, v.phone_thickness
    e = max(t - phone.V_FLOOR, 0.0) / 2
    y0 = c.phone_back_y(t)
    if orientation == "landscape":
        z0 = c.zc - h / 2  # centred on the jaws, camera end at low z
        lens = (e + w - v.camera_from_side, y0, z0 + v.camera_from_top)
    else:
        z0 = c.zc - v.portrait_grip * h  # top of the phone at low z
        lens = (e + v.camera_from_side, y0, z0 + v.camera_from_top)
    body = box(e, e + w, y0, y0 + t, z0, z0 + h)
    body = fillet(body.edges().filter_by(Axis.Y), min(9.0, w / 4))
    body = fillet(body.edges().group_by(Axis.Y)[0] + body.edges().group_by(Axis.Y)[-1], min(2.0, t / 3))
    bump = cyl_y(7.5, y0 - 1.2, y0 + 0.1, lens[0], lens[2])
    return body + bump, lens, (0.0, -1.0, 0.0)


def phone_group(p: Params, orientation: str = "landscape", tilt_deg: float = 0.0,
                with_phone: bool = True) -> list[Placed]:
    c = phone.cradle(p)
    v = p.preview
    if orientation not in orientations(p):
        raise ValueError(f"phone.lugs = {p.phone.lugs!r} leaves the cradle without a {orientation} lug")
    opening = c.opening(v.phone_width, v.phone_thickness)
    if not (c.open_min <= opening <= c.open_max):
        raise ValueError("the preview phone does not fit the cradle's range; adjust [preview] or [phone]")
    place = Rot(tilt_deg, 0, 0) * cradle_to_base(p, orientation)
    out = [
        Placed("phone_frame", place * part(p, "phone_frame"), "head"),
        Placed("phone_jaw", place * phone.jaw_pose(opening) * part(p, "phone_jaw"), "jaw"),
        Placed("phone_screw", place * phone.screw_pose(p, opening) * part(p, "phone_screw"), "screw"),
    ]
    if with_phone:
        body, _, _ = phone_dummy(p, orientation)
        out.append(Placed("phone", place * body, "phone", False))
    return out


def camera_ray(p: Params, orientation: str, tilt_deg: float = 0.0):
    """Rear lens position and viewing direction in the base frame."""
    _, lens, direction = phone_dummy(p, orientation)
    place = Rot(tilt_deg, 0, 0) * cradle_to_base(p, orientation)
    a = place * Pos(*lens)
    b = place * Pos(lens[0] + direction[0], lens[1] + direction[1], lens[2] + direction[2])
    pa, pb = a.position, b.position
    return (pa.X, pa.Y, pa.Z), (pb.X - pa.X, pb.Y - pa.Y, pb.Z - pa.Z)


# ----------------------------------------------------------------------
def brush_dummy(p: Params):
    h = brush.holder_dims(p)
    b = p.brush
    w, t, length = b.handle_width, b.handle_thickness, p.preview.brush_length
    x1 = h.x_wall - brush.BARB
    handle = box(x1 - w, x1, -t / 2, t / 2, h.z_floor, h.z_floor + length)
    bristles = box(x1 - w + 1, x1 - 1, t / 2, t / 2 + 24, h.z_floor + length - 48, h.z_floor + length - 4)
    return handle, bristles


def brush_group(p: Params, tilt_deg: float = 30.0, with_brush: bool = True) -> list[Placed]:
    place = Rot(tilt_deg, 0, 0)
    out = [Placed("brush_holder", place * part(p, "brush_holder"), "head")]
    screw = part(p, "brush_screw")
    for k in (0, 1):
        out.append(Placed(f"brush_screw_{k + 1}", place * brush.screw_pose(p, k) * screw, "screw"))
    if with_brush:
        handle, bristles = brush_dummy(p)
        out.append(Placed("brush", place * handle, "brush", False))
        out.append(Placed("bristles", place * bristles, "bristle", False))
    return out


# ----------------------------------------------------------------------
# Test pieces, put together with the real parts they are tried with
# ----------------------------------------------------------------------
def joint_test_group(p: Params) -> list[Placed]:
    """Ear and lug test pieces on the real bolt and knob (base frame)."""
    return [
        Placed("fit_test_ear", part(p, "fit_test_ear"), "base"),
        Placed("fit_test_lug", part(p, "fit_test_lug"), "head"),
    ] + joint_fasteners(p)


def cradle_test_group(p: Params, opening: float) -> list[Placed]:
    """Cradle test piece with the real jaw and screw (cradle frame)."""
    return [
        Placed("fit_test_cradle", part(p, "fit_test_cradle"), "head"),
        Placed("phone_jaw", phone.jaw_pose(opening) * part(p, "phone_jaw"), "jaw"),
        Placed("phone_screw", phone.screw_pose(p, opening) * part(p, "phone_screw"), "screw"),
    ]


# ----------------------------------------------------------------------
# Print poses
# ----------------------------------------------------------------------
#: How many of each part one complete kit needs.
QUANTITY = {
    "pole_base": 1,
    "collet_nut": 1,
    "tilt_bolt": 1,
    "tilt_knob": 1,
    "phone_frame": 1,
    "phone_jaw": 1,
    "phone_screw": 1,
    "brush_holder": 1,
    "brush_screw": 2,
    "fit_test_nut": 1,
    "fit_test_cradle": 1,
    "fit_test_ear": 1,
    "fit_test_lug": 1,
}

#: Which way up each part goes on the printer, in words.
PRINT_NOTE = {
    "pole_base": "upside down: ear on the bed, collet fingers up",
    "collet_nut": "threaded end on the bed",
    "tilt_bolt": "lying on one of its two flats",
    "tilt_knob": "flat",
    "phone_frame": "on its side: the long C profile flat on the bed",
    "phone_jaw": "standing on its back face, groove up",
    "phone_screw": "standing on its knob",
    "brush_holder": "lying on the lug side, teeth and screw bosses up",
    "brush_screw": "standing on its knob",
    "fit_test_nut": "flat (test piece: for one brush_screw)",
    "fit_test_cradle": "on its side, like phone_frame (test piece: for phone_jaw and phone_screw)",
    "fit_test_ear": "standing on its top edge, like pole_base (test piece: with fit_test_lug)",
    "fit_test_lug": "flat, teeth up (test piece: for fit_test_ear, tilt_bolt and tilt_knob)",
}


def print_pose(p: Params, name: str):
    """A part turned the way it should be printed, resting on z = 0."""
    shape = part(p, name)
    turn = {
        "pole_base": Rot(180, 0, 0),
        "tilt_bolt": Rot(90, 0, 0),
        "phone_jaw": Rot(0, 90, 0),
        "brush_holder": Rot(0, 90, 0),
        "fit_test_ear": Rot(180, 0, 0),
        "fit_test_lug": Rot(0, 90, 0),
    }.get(name)
    if turn is not None:
        shape = turn * shape
    bb = shape.bounding_box()
    return Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * shape
