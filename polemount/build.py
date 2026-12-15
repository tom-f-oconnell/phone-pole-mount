"""Command line: build every part and the print plates, check the design,
draw previews.

    python -m polemount.build                      # uses params.toml
    python -m polemount.build --pole-d 32          # another pole diameter
    python -m polemount.build --set phone.width_max=90 --set brush.handle_width=25
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from build123d import export_step

from . import assembly as A
from . import base, brush, checks, painter, phone, plates, render, stick, verify
from .geom import box
from .joint import JOINT
from .params import Params, load


def file_stem(p: Params, name: str) -> str:
    if name in A.POLE_PARTS:
        return f"{name}_d{p.pole.diameter:g}"
    return name


def export_parts(p: Params, out: Path, names, step: bool, log=print, meshes: dict | None = None) -> list[dict]:
    """Write each part's STL (and STEP); ``meshes`` collects the STL meshes."""
    rows = []
    for name in names:
        t0 = time.time()
        shape = A.print_pose(p, name)
        stem = file_stem(p, name)
        v, t = checks.print_mesh(shape)
        if meshes is not None:
            meshes[name] = (v, t)
        checks.write_stl(out / f"{stem}.stl", v, t, header="polemount binary STL")
        if step:
            export_step(shape, str(out / f"{stem}.step"))
        bb = shape.bounding_box()
        rows.append(
            {
                "name": name,
                "file": f"{stem}.stl",
                "qty": A.QUANTITY[name],
                "size": (bb.size.X, bb.size.Y, bb.size.Z),
                "volume_cm3": shape.volume / 1000.0,
                "note": A.PRINT_NOTE[name],
            }
        )
        log(f"  {stem:22s} {bb.size.X:6.1f} x {bb.size.Y:5.1f} x {bb.size.Z:5.1f} mm   ({time.time() - t0:.1f} s)")
    return rows


# ----------------------------------------------------------------------
def _meshes(parts):
    return [render.mesh_of(q.shape, render.PALETTE[q.color]) for q in parts]


def previews(p: Params, out: Path, log=print) -> list[Path]:
    made = []

    def shot(file, panels, size=(820, 820), columns=2):
        images, labels = [], []
        for label, parts, kwargs in panels:
            images.append(render.render(_meshes(parts), size=size, **kwargs))
            labels.append(label)
        made.append(render.save(render.contact_sheet(images, labels, columns), out / file))
        log(f"  {file}")

    base_parts = A.base_group(p, 110.0)
    front = dict(view_dir=(-1.0, 1.25, -0.45))
    back = dict(view_dir=(1.0, -1.2, -0.4))

    lugs = A.orientations(p)
    if "landscape" in lugs:
        land = base_parts + A.phone_group(p, "landscape", 0.0)
        shot("preview_phone_landscape.png", [("landscape, screen side", land, back), ("landscape, camera side", land, front)])
    if "portrait" in lugs:
        port = base_parts + A.phone_group(p, "portrait", 0.0)
        shot("preview_phone_portrait.png", [("portrait, screen side", port, front), ("portrait, camera side", port, back)])
    tilted = []
    if "landscape" in lugs:
        tilted.append(("landscape, tilted 45 deg to look down", base_parts + A.phone_group(p, "landscape", 45.0), dict(view_dir=(1.0, 0.0, 0.0))))
    if "portrait" in lugs:
        tilted.append(("portrait, tilted 45 deg to look down", base_parts + A.phone_group(p, "portrait", -45.0), dict(view_dir=(-1.0, 0.0, 0.0))))
    shot("preview_phone_tilt.png", tilted, columns=len(tilted))

    br = base_parts + A.brush_group(p, -30.0)
    shot(
        "preview_brush.png",
        [("brush, 30 deg", br, dict(view_dir=(1.0, 0.6, -0.35))), ("brush, from the other side", br, dict(view_dir=(-1.0, 0.9, -0.3)))],
    )

    s = base.socket(p)
    section = dict(view_dir=(0.0, 1.0, -0.12), clip=((0, 0, 0), (0, -1, 0)))
    shot(
        "preview_collet_section.png",
        [("pole clamp, cut through the middle", A.base_group(p, s.depth + 60.0)[:2] + A.base_group(p, s.depth + 60.0)[4:], section)],
        size=(700, 900),
        columns=1,
    )

    pp = A.painter_group(p, 110.0)
    cut = [q for q in A.painter_group(p, 25.0) if q.name in verify.PAINTER_OWN]
    shot(
        "preview_painter.png",
        [
            ("painter's pole, brush 30 deg", pp + A.brush_group(p, -30.0), dict(view_dir=(1.0, 0.6, -0.35))),
            ("painter's pole, landscape", pp + A.phone_group(p, "landscape", 0.0) if "landscape" in lugs else pp, front),
            ("socket on the pole tip, cut through", cut, dict(view_dir=(0.0, 1.0, -0.12), clip=((0, 0, 0), (0, -1, 0)))),
        ],
        size=(700, 820),
        columns=3,
    )

    panels = []
    for which in A.stick_heads(p):
        side = A.CLIP_SIDE[which]
        heads = A.brush_group(p, -30.0) if which == "brush" else A.phone_group(p, which, 0.0)
        label = "brush, 30 deg" if which == "brush" else which
        view = dict(view_dir=(1.0, 0.6, -0.35)) if which == "brush" else front if which == "landscape" else back
        panels.append((f"stick clip, {label}", A.stick_group(p, side, tube_length=60.0) + heads, view))
    shot("preview_stick.png", panels, size=(700, 820), columns=len(panels))

    bed = box(0, p.printer.bed_x, 0, p.printer.bed_y, -1.0, 0.0)
    shot(
        "preview_print_plate.png",
        [
            (pl.title, [A.Placed("bed", bed, "pole", False)] + plates.placed(p, pl), dict(view_dir=(0.35, 1.0, -0.8)))
            for pl in plates.plates(p)
        ],
        size=(1000, 800),
    )

    c = phone.cradle(p)
    shot(
        "preview_fit_tests.png",
        [
            ("cradle test piece, with phone_jaw and phone_screw", A.cradle_test_group(p, c.x_test0 + c.lip + 4.0), dict(view_dir=(-0.6, -1.0, -0.7))),
            ("joint test pieces, with tilt_bolt and tilt_knob", A.joint_test_group(p), dict(view_dir=(-1.0, 0.9, -0.35))),
        ],
        size=(700, 700),
    )
    return made


# ----------------------------------------------------------------------
def write_report(p: Params, out: Path, rows, results, cam, pls=(), name: str = "report.md") -> Path:
    s = base.socket(p)
    c = phone.cradle(p)
    h = brush.holder_dims(p)
    ps = painter.socket(p)
    built = {r["name"] for r in rows}
    lines = [
        "# Build report",
        "",
        f"Pole diameter **{p.pole.diameter:g} mm**.",
        "",
        "## Parts",
        "",
        "| Part | Qty | File | Size on the bed (mm) | Solid volume | Print it |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        sx, sy, sz = r["size"]
        lines.append(
            f"| {r['name']} | {r['qty']} | `{r['file']}` | {sx:.0f} x {sy:.0f} x {sz:.0f} | {r['volume_cm3']:.0f} cm3 | {r['note']} |"
        )
    def volume(names):
        return sum(r["volume_cm3"] * r["qty"] for r in rows if r["name"] in names)

    total, tests = volume(A.KIT_PARTS), volume(A.TEST_PIECES)
    others = [
        (label, volume(set(names) - set(A.TEST_PIECES)))
        for label, names in (("the painter's pole base", A.PAINTER_PARTS), ("the stick clamp", A.STICK_PARTS))
    ]
    others = [(label, v) for label, v in others if v]
    lines += [
        "",
        f"Solid volume of the kit parts listed: {total:.0f} cm3 (the weight depends on infill; "
        f"with 2 mm walls and 40% infill expect very roughly {0.75 * total * 1.27:.0f} g of PETG)."
        + (f"  The test pieces add {tests:.0f} cm3." if tests else "")
        + "".join(f"  {label[0].upper() + label[1:]} adds {v:.0f} cm3." for label, v in others),
        "",
        "## Key dimensions",
        "",
        f"- Pole socket: bore {2 * s.r_bore:.1f} mm, {s.depth:.0f} mm deep, {s.n_slots} collet fingers.",
        f"- Collet nut: {2 * base.nut_radius(s, p):.0f} mm across, {base.nut_length(s, p):.0f} mm long; "
        f"thread {s.spec.major_d:.1f} x {s.spec.pitch:g} mm.",
        f"- Base height, finger tips to top of ear: {s.height:.0f} mm.",
        f"- Phone clamp: phones {p.phone.width_min:g} to {p.phone.width_max:g} mm wide and up to {p.phone.thickness_max:g} mm thick (with case).",
        f"- Phone clamp screw: M12 x 3 printed thread, {c.screw_len:.0f} mm long.",
        f"- Brush sleeve: {h.wi:.0f} x {h.ti:.0f} mm opening, {p.brush.grip_length:g} mm deep.",
        f"- Tilt joint: {JOINT.n_teeth} teeth, locks every {JOINT.step_deg:g} degrees.",
        f"- Painter's pole base: screws onto a {p.painter.thread_diameter:g} mm tip of {p.painter.thread_pitch:g} mm "
        f"pitch, {painter.THREAD_LEN:g} mm of thread, {ps.height:.0f} mm tall; one brush_screw locks it.",
    ]
    if "stick_clamp" in built:  # (the stub's offset takes building the heads)
        k = stick.clamp_dims(p, A.stick_offset(p))
        lines.append(
            f"- Stick clamp: grips a {k.tube_range[0]:.1f} to {k.tube_range[1]:.1f} mm tube with two "
            f"{k.screw_len:g} mm stick_screws; its {2 * k.r_stub:g} mm stub (for pole_base) stands {k.offset:g} mm off "
            f"the stick, for a clip head up to {p.stick.head_width:g} mm across."
        )
    lines.append("")
    if pls:
        lines += [
            "## Print plates",
            "",
            "Open `plates/*.3mf` in PrusaSlicer: every part is placed, the way up it prints.  Each part "
            "sets 0.2 mm layers, and the tall ones a brim; kit parts also set walls, infill and solid "
            "layers.  Everything else comes from the profiles you pick.",
            "",
            "| File | Parts |",
            "|---|---|",
        ]
        for pl in pls:
            counts: dict[str, int] = {}
            for slot in pl.slots:
                counts[slot.name] = counts.get(slot.name, 0) + 1
            parts = ", ".join(f"{n} x {k}" if k > 1 else n for n, k in counts.items())
            lines.append(f"| `plates/{pl.stem}.3mf` | {parts} |")
        lines.append("")
    if cam:
        lines += [
            "## Camera clearance",
            "",
            "Angle between the rear lens axis and the nearest part of the mount or pole "
            "(1.5 m of pole included).  Nothing is in the picture while this angle is larger "
            "than the lens's half field of view: about 60 degrees for a 0.5x ultra-wide "
            "(corner to corner), 42 for the main 1x lens, 15 for a 3x tele.",
            "",
            "| Tilted down by | " + " | ".join(cam) + " |",
            "|---|" + "---|" * len(cam),
        ]
        tilts = [row[0] for row in next(iter(cam.values()))]
        for k, tilt in enumerate(tilts):
            cells = [f"{rows[k][1]:.0f} deg ({rows[k][2]})" for rows in cam.values()]
            lines.append(f"| {tilt} deg | " + " | ".join(cells) + " |")
        lines.append("")
    if results:
        failed = [r for r in results if not r.ok]
        lines += ["## Checks", "", f"{len(results) - len(failed)} of {len(results)} passed.", "", "```"]
        lines += [r.line() for r in results]
        lines += ["```", ""]
    path = out / name
    path.write_text("\n".join(lines))
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="polemount.build", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--params", default="params.toml", help="parameter file (default: params.toml)")
    ap.add_argument("--set", action="append", default=[], metavar="SECTION.KEY=VALUE", help="override one parameter (repeatable)")
    ap.add_argument("--pole-d", type=float, metavar="MM", help="shortcut for --set pole.diameter=MM")
    ap.add_argument("--out", default="out", help="output folder (default: out)")
    ap.add_argument("--only", metavar="PARTS", help="comma separated part names to export and check (default: all; skips previews)")
    ap.add_argument("--no-step", action="store_true", help="write STL only, skip STEP")
    ap.add_argument("--no-previews", action="store_true", help="skip the preview pictures")
    ap.add_argument("--no-checks", action="store_true", help="skip the design checks")
    ap.add_argument("--sweep", action="store_true", help="check every 15 degree tilt step (slower)")
    args = ap.parse_args(argv)

    overrides = list(args.set)
    if args.pole_d is not None:
        overrides.append(f"pole.diameter={args.pole_d}")
    params_file = Path(args.params)
    try:
        p: Params = load(params_file if params_file.exists() else None, overrides)
    except (ValueError, KeyError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 2

    names = A.PART_NAMES if not args.only else tuple(n.strip() for n in args.only.split(","))
    unknown = [n for n in names if n not in A.PART_NAMES]
    if unknown:
        print(f"error: unknown part(s) {unknown}; choose from {', '.join(A.PART_NAMES)}", file=sys.stderr)
        return 2

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    print(f"Pole diameter {p.pole.diameter:g} mm -> {out}/")
    print("Parts:")
    meshes: dict = {}
    rows = export_parts(p, out, names, step=not args.no_step, meshes=meshes)

    results, cam = [], {}
    partial = args.only is not None
    pls = []
    if not partial:
        pls = plates.plates(p)
        print("Plates:")
        for path in plates.write(p, pls, meshes, out / "plates"):
            print(f"  {path.relative_to(out)}")
    if not args.no_checks:
        print("Checks:")
        log = lambda s: print("  " + s)  # noqa: E731
        if partial:
            # Only what was asked for: the parts themselves, and the pole
            # clamp as a pair when both halves are being rebuilt.
            results = verify.check_parts(p, names)
            if set(A.POLE_PARTS) <= set(names):
                results += verify.check_collet(p) + verify.check_pole_clamp(p)
            if {"fit_test_ear", "fit_test_lug"} <= set(names):
                results += verify.check_joint_test(p)
            if "fit_test_cradle" in names:
                results += verify.check_cradle_test(p)
            if "painter_base" in names:
                results += verify.check_painter(p, args.sweep)
            if set(A.STICK_PARTS) <= set(names):
                results += verify.check_stick(p)
            for r in results:
                log(r.line())
        else:
            results = verify.run(p, sweep=args.sweep, log=log)
            cam = verify.camera_tilt_table(p)
    if not args.no_previews and not partial:
        print("Previews:")
        previews(p, out)
    report = write_report(p, out, rows, results, cam, pls, name="report_partial.md" if partial else "report.md")
    failed = [r for r in results if not r.ok]
    print(f"Report: {report}   ({time.time() - t0:.0f} s)")
    if failed:
        print(f"{len(failed)} check(s) FAILED", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
