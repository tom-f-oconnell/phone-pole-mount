"""Preview pictures: the shared renderer (cad-render) and this project's colours."""

from cad_render import Mesh, contact_sheet, mesh_of, render, save, tessellate  # noqa: F401

PALETTE = {
    "base": (0.93, 0.55, 0.20),
    "nut": (0.25, 0.28, 0.33),
    "bolt": (0.25, 0.28, 0.33),
    "knob": (0.25, 0.28, 0.33),
    "head": (0.20, 0.55, 0.80),
    "jaw": (0.93, 0.55, 0.20),
    "screw": (0.25, 0.28, 0.33),
    "pole": (0.80, 0.82, 0.85),
    "phone": (0.16, 0.17, 0.20),
    "lens": (0.55, 0.75, 0.95),
    "brush": (0.72, 0.56, 0.38),
    "bristle": (0.92, 0.90, 0.82),
    "clip": (0.47, 0.52, 0.42),
}
