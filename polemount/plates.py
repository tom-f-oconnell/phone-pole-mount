"""Print plates: the parts laid out on the printer's bed, written as PrusaSlicer
projects with the per-object settings the parts need.

* Plate 1: the fit tests, with the real parts they are tried with.  It does
  not depend on the pole, so it can be printed first.
* Plate 2 on: the whole kit, on one plate unless a big pole's clamp needs a
  second.
* Then one plate for each other kind of pole: what it takes, on top of the
  kit, to mount the heads on a painter's pole or a stick clip.

Every part keeps its print orientation and at most turns about the vertical
axis, so that its long side runs across the bed.  Parts go in rows, deepest
first, with their brims and a gap counted in.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from build123d import Pos, Rot
from cad_build import threemf

from . import assembly as A
from .params import Params

MARGIN = 5.0  # kept clear along the edges of the bed
GAP = 6.0  # between parts, brims included

#: Brim width (mm) for the parts that stand tall on a small footprint.
BRIM = {"pole_base": 8.0, "fit_test_ear": 8.0, "phone_screw": 5.0, "painter_base": 8.0, "stick_screw": 5.0}

#: Plate 1: the test pieces and the real parts they are tried with.
FIT_TESTS = {
    "fit_test_nut": 1,
    "brush_screw": 1,
    "tilt_bolt": 1,
    "tilt_knob": 1,
    "fit_test_cradle": 1,
    "phone_jaw": 1,
    "phone_screw": 1,
    "fit_test_ear": 1,
    "fit_test_lug": 1,
    "fit_test_painter": 1,
}

#: The plates for the other poles: (file stem, title, parts).  The painter's
#: base locks with a brush_screw; the stick clamp carries the kit's pole base.
ADAPTERS = (
    ("painter", "for a painter's pole", {"painter_base": 1, "brush_screw": 1}),
    ("stick", "for a stick clip", {"stick_clamp": 1, "stick_clamp_cap": 1, "stick_screw": 2}),
)

#: Picture colour of each part on the plates (anything else is "nut").
COLOR = {
    "pole_base": "base",
    "phone_jaw": "jaw",
    "fit_test_ear": "base",
    "phone_frame": "head",
    "brush_holder": "head",
    "fit_test_cradle": "head",
    "fit_test_lug": "head",
    "painter_base": "base",
    "fit_test_painter": "base",
    "stick_clamp": "base",
    "stick_clamp_cap": "jaw",
}


@dataclass
class Slot:
    name: str
    x: float  # centre of the part on the bed
    y: float
    turned: bool  # turned 90 degrees about the vertical axis


@dataclass
class Plate:
    stem: str
    title: str
    kit: bool  # parts to use (full-strength settings) rather than fit tests
    slots: list[Slot]
    group: str = "kit"  # "tests", "kit", or the pole an adapter plate is for


def walls(nozzle: float) -> int:
    """Wall count for about 2 mm of wall (3 at 0.6 mm, 5 at 0.4 mm)."""
    return math.ceil(2.0 / (1.125 * nozzle) - 0.05)


def settings(p: Params, name: str, kit: bool) -> dict[str, str]:
    """PrusaSlicer settings stored on one object; the rest come from the profile.

    Every part gets 0.2 mm layers, which its threads or teeth need whatever
    the print profile says.  Kit parts also get the walls and infill the
    strength estimates assume; fit tests only test fit.
    """
    out = {"layer_height": "0.2"}
    if kit:
        out.update(
            perimeters=str(walls(p.printer.nozzle)),
            fill_density="40%",
            top_solid_layers="5",
            bottom_solid_layers="5",
        )
    if name in BRIM:
        out["brim_width"] = f"{BRIM[name]:g}"
    return out


def footprint(p: Params, name: str) -> tuple[float, float, float, bool]:
    """(width, depth, height, turned) of a part on the bed, brim included."""
    size = A.print_pose(p, name).bounding_box().size
    w, d, turned = size.X, size.Y, size.Y > size.X
    if turned:
        w, d = d, w
    b = 2 * BRIM.get(name, 0.0)
    return w + b, d + b, size.Z, turned


def pack(items, bed_x: float, bed_y: float) -> list[list[tuple[str, float, float]]]:
    """Put rectangles on as few beds as needed, in rows, deepest first.

    ``items`` are (name, width, depth).  Returns, for each bed, the
    (name, x, y) centre of every rectangle on it; each bed's layout is
    centred on the bed.
    """
    room_x, room_y = bed_x - 2 * MARGIN, bed_y - 2 * MARGIN
    beds: list[list[dict]] = []  # rows: y (front edge), depth, x (next free), placed
    for name, w, d in sorted(items, key=lambda it: (-it[2], -it[1])):
        if w > room_x or d > room_y:
            raise ValueError(f"{name} ({w:.0f} x {d:.0f} mm with its brim) does not fit a {bed_x:g} x {bed_y:g} mm bed")
        row = next((r for rows in beds for r in rows if r["x"] + w <= room_x and d <= r["depth"]), None)
        if row is None:
            rows = next((rows for rows in beds if rows[-1]["y"] + rows[-1]["depth"] + GAP + d <= room_y), None)
            if rows is None:
                rows = []
                beds.append(rows)
            y = rows[-1]["y"] + rows[-1]["depth"] + GAP if rows else 0.0
            row = {"y": y, "depth": d, "x": 0.0, "placed": []}
            rows.append(row)
        row["placed"].append((name, row["x"] + w / 2, row["y"] + d / 2))
        row["x"] += w + GAP
    out = []
    for rows in beds:
        used_x = max(r["x"] - GAP for r in rows)
        used_y = rows[-1]["y"] + rows[-1]["depth"]
        dx, dy = MARGIN + (room_x - used_x) / 2, MARGIN + (room_y - used_y) / 2
        out.append([(n, x + dx, y + dy) for r in rows for n, x, y in r["placed"]])
    return out


def plates(p: Params) -> list[Plate]:
    bed = p.printer

    def lay_out(counts: dict[str, int]) -> list[list[Slot]]:
        items, turned = [], {}
        for name, n in counts.items():
            w, d, h, turned[name] = footprint(p, name)
            if h > bed.bed_z - 1.0:
                raise ValueError(f"{name} is {h:.0f} mm tall, more than the {bed.bed_z:g} mm the printer takes")
            items += [(name, w, d)] * n
        return [[Slot(n, x, y, turned[n]) for n, x, y in on_bed] for on_bed in pack(items, bed.bed_x, bed.bed_y)]

    tests = lay_out(FIT_TESTS)
    kit = lay_out({n: A.QUANTITY[n] for n in A.KIT_PARTS})
    out, k = [], 0
    for i, slots in enumerate(tests):
        k += 1
        part = f", {i + 1} of {len(tests)}" if len(tests) > 1 else ""
        out.append(Plate(f"plate_{k}_fit_tests", f"plate {k}: fit tests (print first){part}", False, slots, "tests"))
    d = p.pole.diameter
    for i, slots in enumerate(kit):
        k += 1
        part = f", {i + 1} of {len(kit)}" if len(kit) > 1 else ""
        out.append(Plate(f"plate_{k}_kit_d{d:g}", f"plate {k}: the kit for a {d:g} mm pole{part}", True, slots))
    for group, title, counts in ADAPTERS:
        laid = lay_out(counts)
        # The stick clamp's stub is sized for the kit's pole base.
        stem = f"{group}_d{d:g}" if any(n in A.POLE_PARTS for n in counts) else group
        for i, slots in enumerate(laid):
            k += 1
            part = f", {i + 1} of {len(laid)}" if len(laid) > 1 else ""
            out.append(Plate(f"plate_{k}_{stem}", f"plate {k}: {title}{part}", True, slots, group))
    return out


def placed(p: Params, plate: Plate) -> list[A.Placed]:
    """The parts of a plate where they sit on the bed."""
    out = []
    for s in plate.slots:
        shape = A.print_pose(p, s.name)
        if s.turned:
            shape = Rot(0, 0, 90) * shape
        out.append(A.Placed(s.name, Pos(s.x, s.y, 0) * shape, COLOR.get(s.name, "nut")))
    return out


def write(p: Params, pls: list[Plate], meshes: dict, folder: Path) -> list[Path]:
    """One 3MF per plate.  ``meshes`` maps part names to their STL meshes."""
    files = []
    for pl in pls:
        objects: dict[str, threemf.PlateObject] = {}
        for s in pl.slots:
            ob = objects.get(s.name)
            if ob is None:
                v, t = meshes[s.name]
                if s.turned:
                    v = np.column_stack([-v[:, 1], v[:, 0], v[:, 2]])
                ob = objects[s.name] = threemf.PlateObject(s.name, v, t, [], settings(p, s.name, pl.kit))
            ob.positions.append((s.x, s.y))
        files.append(threemf.write(folder / f"{pl.stem}.3mf", list(objects.values())))
    return files
