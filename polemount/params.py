"""User parameters, loaded from ``params.toml`` and validated.

Everything a user is expected to touch lives here.  Dimensions that follow
from these (wall thicknesses, thread sizes, lengths...) are derived in the
part modules so the parts stay consistent with each other.
All lengths are millimetres, all angles degrees.
"""

from __future__ import annotations

import dataclasses
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Pole:
    #: Outside diameter of the pole end the mount slips over.
    diameter: float = 25.0
    #: Radial gap between pole and socket before the collet is tightened.
    clearance: float = 0.3


@dataclass
class Fit:
    #: Radial gap in every screw thread.  Raise it if threads bind.
    thread_clearance: float = 0.35
    #: Gap per side in sliding fits (the phone jaw on its rail).
    slide_clearance: float = 0.25
    #: Radial gap of plain holes around a bolt.
    hole_clearance: float = 0.5


@dataclass
class Painter:
    """The threaded tip of a painter's extension pole (painter_base only)."""

    #: Crest diameter and pitch of the pole tip's thread (3/4"-5 Acme).
    thread_diameter: float = 19.05
    thread_pitch: float = 5.08
    #: Gap per side between the tip's thread and the printed socket's.
    clearance: float = 0.4


@dataclass
class Stick:
    """A stick clip's top section, for stick_clamp and stick_clamp_cap only."""

    #: Outside diameter of the stick's top section, just below its clip head.
    tube_diameter: float = 20.0
    #: Widest the clip head gets across, so the mount can sit clear beside it.
    head_width: float = 40.0


@dataclass
class Phone:
    #: Narrowest and widest phone (with its case) the clamp must take.
    width_min: float = 58.0
    width_max: float = 84.0
    #: Thickest phone (with its case).
    thickness_max: float = 13.0
    #: Length of phone edge each jaw covers.
    jaw_width: float = 36.0
    #: Small ridges on the jaw faces that stop the phone sliding out.
    grip_ridges: bool = True
    #: Which tilt lugs the cradle gets: "both", "landscape" or "portrait".
    lugs: str = "both"


@dataclass
class Brush:
    #: Largest cross-section of the brush handle where it enters the mount.
    handle_width: float = 22.0
    handle_thickness: float = 13.0
    #: How much of the handle is swallowed by the mount.
    grip_length: float = 55.0


@dataclass
class Preview:
    """Only used for pictures and the camera check; never changes a part."""

    phone_width: float = 76.0
    phone_height: float = 160.0
    phone_thickness: float = 10.0
    #: Rear camera lens position, measured from the top and side phone edges.
    camera_from_top: float = 22.0
    camera_from_side: float = 22.0
    #: Half angle of the widest lens (60 covers a 120 degree ultra-wide).
    camera_half_fov: float = 60.0
    brush_length: float = 180.0
    #: Portrait: where along the phone the jaws sit (0 = top edge, 1 = bottom).
    portrait_grip: float = 0.58
    #: Height of the stick clip's head above the clamp.
    stick_head_height: float = 150.0


@dataclass
class Printer:
    """Only used to lay out the print plates; never changes a part."""

    #: Bed size and the tallest part it can print (an Original Prusa i3 MK3S).
    bed_x: float = 250.0
    bed_y: float = 210.0
    bed_z: float = 210.0
    #: Nozzle diameter; sets how many walls the plates ask for (about 2 mm).
    nozzle: float = 0.6


@dataclass
class Params:
    pole: Pole = field(default_factory=Pole)
    fit: Fit = field(default_factory=Fit)
    phone: Phone = field(default_factory=Phone)
    brush: Brush = field(default_factory=Brush)
    painter: Painter = field(default_factory=Painter)
    stick: Stick = field(default_factory=Stick)
    preview: Preview = field(default_factory=Preview)
    printer: Printer = field(default_factory=Printer)

    # ------------------------------------------------------------------
    def validate(self) -> "Params":
        def rng(name, v, lo, hi):
            if not (lo <= v <= hi):
                raise ValueError(f"{name} = {v} is outside the supported range {lo}..{hi}")

        rng("pole.diameter", self.pole.diameter, 10.0, 60.0)
        rng("pole.clearance", self.pole.clearance, 0.0, 1.0)
        rng("fit.thread_clearance", self.fit.thread_clearance, 0.1, 0.8)
        rng("fit.slide_clearance", self.fit.slide_clearance, 0.05, 0.6)
        rng("fit.hole_clearance", self.fit.hole_clearance, 0.2, 1.0)
        rng("phone.width_min", self.phone.width_min, 40.0, 100.0)
        rng("phone.width_max", self.phone.width_max, self.phone.width_min + 5.0, 130.0)
        rng("phone.thickness_max", self.phone.thickness_max, 7.0, 20.0)
        rng("phone.jaw_width", self.phone.jaw_width, 30.0, 60.0)
        if self.phone.lugs not in ("both", "landscape", "portrait"):
            raise ValueError(f"phone.lugs = {self.phone.lugs!r} must be both, landscape or portrait")
        rng("brush.handle_width", self.brush.handle_width, 10.0, 45.0)
        rng("brush.handle_thickness", self.brush.handle_thickness, 6.0, 28.0)
        rng("brush.grip_length", self.brush.grip_length, 50.0, 90.0)
        rng("painter.thread_diameter", self.painter.thread_diameter, 15.0, 30.0)
        rng("painter.thread_pitch", self.painter.thread_pitch, 3.0, 7.0)
        rng("painter.clearance", self.painter.clearance, 0.1, 1.0)
        rng("stick.tube_diameter", self.stick.tube_diameter, 10.0, 40.0)
        rng("stick.head_width", self.stick.head_width, 10.0, 120.0)
        rng("preview.stick_head_height", self.preview.stick_head_height, 20.0, 400.0)
        rng("printer.bed_x", self.printer.bed_x, 120.0, 1000.0)
        rng("printer.bed_y", self.printer.bed_y, 120.0, 1000.0)
        rng("printer.bed_z", self.printer.bed_z, 100.0, 1000.0)
        rng("printer.nozzle", self.printer.nozzle, 0.25, 1.2)
        return self

    def set(self, dotted: str, value: str) -> None:
        """Apply one ``section.key=value`` override (as used by the CLI)."""
        section, _, key = dotted.partition(".")
        if not key or not hasattr(self, section):
            raise KeyError(f"unknown parameter '{dotted}' (expected section.key)")
        target = getattr(self, section)
        if not hasattr(target, key):
            raise KeyError(f"unknown parameter '{dotted}'")
        current = getattr(target, key)
        if isinstance(current, bool):
            parsed = value.strip().lower() in ("1", "true", "yes", "on")
        else:
            parsed = type(current)(value)
        setattr(target, key, parsed)

    def as_dict(self) -> dict:
        return dataclasses.asdict(self)


def load(path: str | Path | None = None, overrides: list[str] | None = None) -> Params:
    """Read ``params.toml`` (if given), apply ``section.key=value`` overrides."""
    p = Params()
    if path is not None:
        data = tomllib.loads(Path(path).read_text())
        for section, values in data.items():
            if not isinstance(values, dict):
                raise KeyError(f"top-level key '{section}' must be a [section]")
            for key, value in values.items():
                p.set(f"{section}.{key}", str(value))
    for item in overrides or []:
        dotted, sep, value = item.partition("=")
        if not sep:
            raise ValueError(f"override '{item}' is not of the form section.key=value")
        p.set(dotted.strip(), value.strip())
    return p.validate()
