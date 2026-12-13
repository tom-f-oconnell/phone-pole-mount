"""Run every geometric check on one parameter set and report the results."""

from __future__ import annotations

import copy
from dataclasses import dataclass

from . import assembly as A
from . import base, checks, painter, phone, plates, stick
from .joint import JOINT
from .params import Params


@dataclass
class Result:
    name: str
    ok: bool
    detail: str

    def line(self) -> str:
        return f"{'PASS' if self.ok else 'FAIL'}  {self.name}: {self.detail}"


#: Area (mm2) of steeper-than-45-degree overhang tolerated per part.  The bolt
#: prints lying down, so the underside of its thread is allowed to overhang.
STEEP_LIMIT = {"tilt_bolt": 80.0}
STEEP_DEFAULT = 15.0
#: Longest flat roof the printer is asked to bridge, mm.
BRIDGE_LIMIT = 30.0


def _fmt(pairs) -> str:
    return ", ".join(f"{a} x {b} = {v:.1f} mm3" for a, b, v in pairs) or "none"


def check_parts(p: Params, names=A.PART_NAMES) -> list[Result]:
    out = []
    for name in names:
        shape = A.print_pose(p, name)
        problems = checks.solid_problems(shape)
        mesh = checks.mesh_report(shape)
        if not mesh.watertight:
            problems.append(f"mesh has {mesh.open_edges} open and {mesh.non_manifold_edges} non-manifold edges")
        if abs(mesh.volume - shape.volume) > 0.01 * shape.volume:
            problems.append("mesh volume differs from solid volume")
        out.append(Result(f"solid {name}", not problems, "; ".join(problems) or f"one watertight body, {mesh.triangles} triangles"))
        oh = checks.overhangs(shape)
        limit = STEEP_LIMIT.get(name, STEEP_DEFAULT)
        ok = oh.steep_area <= limit and oh.bridge_span <= BRIDGE_LIMIT and oh.bed_area > 100.0
        out.append(
            Result(
                f"printable {name}",
                ok,
                f"{oh.bed_area:.0f} mm2 on the bed, {oh.steep_area:.0f} mm2 steeper than 45 deg "
                f"(limit {limit:.0f}), longest bridge {oh.bridge_span:.0f} mm",
            )
        )
    return out


def check_fit(p: Params, base_parts=None, where: str = "") -> list[Result]:
    """Nothing passes through anything else in the three assembled mounts.

    ``base_parts`` replace the pole clamp (and pole), ``where`` names them.
    """
    out = []
    base_parts = A.base_group(p, 120.0) if base_parts is None else base_parts
    groups = [(f"phone {o}", A.phone_group(p, o, 0.0)) for o in A.orientations(p)]
    groups.append(("brush", A.brush_group(p, -30.0)))
    for label, group in groups:
        bad = checks.interferences(base_parts + group)
        out.append(Result(f"no interference, {label}{where}", not bad, _fmt(bad)))
    return out


def check_clamp_travel(p: Params) -> list[Result]:
    """The jaw and its screw run clear over the whole range and at the gap."""
    c = phone.cradle(p)
    frame = A.Placed("phone_frame", A.part(p, "phone_frame"), "head")
    out = []
    for label, opening in (
        ("narrowest phone", c.open_min),
        ("widest phone", c.open_max),
        ("assembly gap", c.x_gap0 + 0.5),
    ):
        moving = [
            A.Placed("phone_jaw", phone.jaw_pose(opening) * A.part(p, "phone_jaw"), "jaw"),
            A.Placed("phone_screw", phone.screw_pose(p, opening) * A.part(p, "phone_screw"), "screw"),
        ]
        bad = checks.interferences([frame] + moving)
        out.append(Result(f"clamp runs clear, {label}", not bad, _fmt(bad)))
    # The screw must still be in its thread at both ends of the travel.
    f = phone.FLANGE
    knob_gap = (c.open_min + phone.JAW_FRONT + f.flange_len + f.neck_len + c.screw_len) - c.x_tower1
    out.append(Result("clamp screw long enough", knob_gap >= 0.5, f"{knob_gap:.1f} mm of thread left at the narrowest phone"))
    return out


def portrait_high_grip(p: Params) -> Params:
    """Same parameters, but with the preview phone slid up above the ear."""
    q = copy.deepcopy(p)
    c = phone.cradle(p)
    room = c.lug_p[1] - JOINT.ear_reach - 1.0 - c.zc  # jaw centre to ear top
    q.preview.portrait_grip = max(0.5, 1.0 - room / p.preview.phone_height)
    return q


def check_tilt(p: Params, sweep: bool = False, base_parts=None, where: str = "") -> list[Result]:
    """The heads swing through their advertised range without touching the base.

    ``base_parts`` replace the pole clamp (and pole), ``where`` names them.
    """
    step = int(JOINT.step_deg)
    angles = list(range(-90, 91, step)) if sweep else [-90, -45, 45, 90]
    base_parts = A.base_group(p, 400.0) if base_parts is None else base_parts
    out = []

    def run(label, make, angles):
        bad = []
        for a in angles:
            hits = checks.cross_interferences(make(a), base_parts)
            if hits:
                bad.append(f"{a:+d} deg ({_fmt(hits)})")
        span = f"{min(angles):+d}..{max(angles):+d} deg"
        out.append(Result(f"tilt range, {label}{where}", not bad, "; ".join(bad) or f"clear over {span}"))

    if "landscape" in A.orientations(p):
        run("phone landscape", lambda a: A.phone_group(p, "landscape", a), angles)
    if "portrait" in A.orientations(p):
        run("phone portrait, looking down", lambda a: A.phone_group(p, "portrait", a), [a for a in angles if a < 0])
        hi = portrait_high_grip(p)
        run(
            "phone portrait, looking up (phone slid up)",
            lambda a: A.phone_group(hi, "portrait", a),
            [a for a in angles if a > 0],
        )
    run("brush", lambda a: A.brush_group(p, a), angles)
    return out


def camera_angles(p: Params) -> dict[str, tuple[float, str]]:
    """Per orientation: how far (deg) the nearest mount part is from the lens axis."""
    base_parts = A.base_group(p, 1500.0)
    out = {}
    for orientation in A.orientations(p):
        mount = base_parts + A.phone_group(p, orientation, 0.0, with_phone=False)
        lens, direction = A.camera_ray(p, orientation, 0.0)
        out[orientation] = checks.camera_clearance(lens, direction, mount)
    return out


#: Tilt direction that points the rear camera downward, per orientation.
LOOK_DOWN = {"landscape": 1.0, "portrait": -1.0}


def camera_tilt_table(p: Params, tilts=(0, 15, 30, 45, 60, 75)) -> dict[str, list[tuple[int, float, str]]]:
    """Camera clearance as the phone is tilted to look down, pole included."""
    base_parts = A.base_group(p, 1500.0)
    table = {}
    for orientation in A.orientations(p):
        rows = []
        for tilt in tilts:
            angle = LOOK_DOWN[orientation] * tilt
            mount = base_parts + A.phone_group(p, orientation, angle, with_phone=False)
            lens, direction = A.camera_ray(p, orientation, angle)
            clear, who = checks.camera_clearance(lens, direction, mount)
            rows.append((tilt, clear, who))
        table[orientation] = rows
    return table


def check_camera(p: Params) -> list[Result]:
    out = []
    need = p.preview.camera_half_fov
    for orientation, (angle, who) in camera_angles(p).items():
        out.append(
            Result(
                f"camera view clear, {orientation}",
                angle > need,
                f"nearest part ({who}) is {angle:.0f} deg off the lens axis; the lens sees {need:.0f} deg",
            )
        )
    return out


def check_collet(p: Params) -> list[Result]:
    """Sanity of the pole clamp's proportions."""
    s = base.socket(p)
    out = [
        Result("pole engagement", s.depth >= 1.4 * 2 * s.r_pole or s.depth >= 40.0, f"pole goes {s.depth:.0f} mm into the socket"),
        Result("collet fingers", s.n_slots >= 4 and s.finger_len >= 16.0, f"{s.n_slots} fingers, {s.finger_len:.0f} mm long, {s.finger_t:.1f} mm thick"),
    ]
    return out


def check_pole_clamp(p: Params) -> list[Result]:
    """Base, nut, bolt and knob together on the pole."""
    bad = checks.interferences(A.base_group(p, 120.0))
    return [Result("no interference, pole clamp", not bad, _fmt(bad))]


def check_joint_test(p: Params) -> list[Result]:
    """The ear and lug test pieces go together on the real bolt and knob."""
    bad = checks.interferences(A.joint_test_group(p))
    return [Result("no interference, joint test pieces", not bad, _fmt(bad))]


def check_cradle_test(p: Params) -> list[Result]:
    """The real jaw and screw run on the cradle test piece, gap to far end."""
    c = phone.cradle(p)
    out = []
    for label, opening in (("assembly gap", c.x_gap0 + 0.5), ("far end", c.x_test0 + c.lip)):
        bad = checks.interferences(A.cradle_test_group(p, opening))
        out.append(Result(f"cradle test piece runs clear, {label}", not bad, _fmt(bad)))
    return out


#: Parts of the painter's pole group that differ from the pole clamp's (the
#: tilt bolt and knob are the same, in the same place).
PAINTER_OWN = ("painter_base", "lock_screw", "pole")


def check_painter(p: Params, sweep: bool = False) -> list[Result]:
    """The painter's pole base on a pole tip, with every head, over the tilt range."""
    s = painter.socket(p)
    group = A.painter_group(p, 120.0)
    bad = checks.interferences(group)
    out = [
        Result(
            "painter's pole thread",
            s.crest >= painter.MIN_CREST - 1e-9,
            f"socket thread reaches {s.depth:.2f} mm into the tip's ({s.depth / (s.pitch / 2):.0%} of an Acme thread), "
            f"crest {s.crest:.2f} mm, {painter.THREAD_LEN:g} mm deep",
        ),
        Result("no interference, painter's pole base on its pole", not bad, _fmt(bad)),
    ]
    own = [q for q in group if q.name in PAINTER_OWN]
    tall = [q for q in A.painter_group(p, 400.0) if q.name in PAINTER_OWN]
    return out + check_fit(p, own, " (painter's pole)") + check_tilt(p, sweep, tall, " (painter's pole)")


def check_stick(p: Params) -> list[Result]:
    """The pole base on the stick clamp, and every head beside the clip head.

    The heads stand level, and tilt away from the clip head as far as they go.
    """
    off = A.stick_offset(p)
    k = stick.clamp_dims(p, off)
    lo, hi = k.tube_range
    bad = checks.interferences(A.stick_group(p, 1))
    out = [
        Result(
            "no interference, stick clamp with the pole base",
            not bad,
            _fmt(bad) if bad else f"stub {off:g} mm off the stick, clamp takes {lo:.1f} to {hi:.1f} mm tubes",
        )
    ]
    for which in A.stick_heads(p):
        side = A.CLIP_SIDE[which]
        own = [q for q in A.stick_group(p, side) if q.name.startswith(("stick", "clip"))]
        tilts = [side * a for a in (0, 45, 90)]
        bad = []
        for a in tilts:
            hits = checks.cross_interferences(A.head_group(p, which, a), own)
            if hits:
                bad.append(f"{a:+d} deg ({_fmt(hits)})")
        span = f"{min(tilts):+d}..{max(tilts):+d} deg"
        out.append(
            Result(
                f"clear of the stick clip, {which}",
                not bad,
                "; ".join(bad) or f"clip head up to {p.stick.head_width:g} mm across; clear over {span}",
            )
        )
    return out


def check_plates(p: Params) -> list[Result]:
    """Every plate's parts lie on the bed, brims included, and apart."""
    bed = p.printer
    out = []
    for pl in plates.plates(p):
        boxes, problems = [], []
        for q in plates.placed(p, pl):
            bb = q.shape.bounding_box()
            b = plates.BRIM.get(q.name, 0.0)
            boxes.append((bb.min.X - b, bb.min.Y - b, bb.max.X + b, bb.max.Y + b))
            if boxes[-1][0] < 0 or boxes[-1][1] < 0 or boxes[-1][2] > bed.bed_x or boxes[-1][3] > bed.bed_y:
                problems.append(f"{q.name} is off the bed")
            if bb.max.Z > bed.bed_z - 1.0:
                problems.append(f"{q.name} is too tall")
        gap = min(
            (max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3]) for i, a in enumerate(boxes) for b in boxes[i + 1 :]),
            default=float("inf"),
        )
        if gap < plates.GAP - 0.5:
            problems.append(f"parts only {gap:.1f} mm apart")
        out.append(
            Result(
                f"fits the bed, {pl.stem}",
                not problems,
                "; ".join(problems) or f"{len(boxes)} parts on the {bed.bed_x:g} x {bed.bed_y:g} mm bed, {gap:.0f} mm or more apart",
            )
        )
    return out


def run(p: Params, sweep: bool = False, log=print) -> list[Result]:
    results: list[Result] = []
    stages = (
        check_parts,
        check_collet,
        check_fit,
        check_clamp_travel,
        lambda q: check_tilt(q, sweep),
        check_camera,
        check_joint_test,
        check_cradle_test,
        lambda q: check_painter(q, sweep),
        check_stick,
        check_plates,
    )
    for stage in stages:
        for r in stage(p):
            results.append(r)
            log(r.line())
    return results
