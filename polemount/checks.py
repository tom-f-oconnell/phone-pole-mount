"""Design checks that can be computed from the geometry alone.

They do not replace a test print, but they do catch the mistakes a parametric
model is prone to: parts that pass through each other, threads that are out of
phase, meshes a slicer would reject, features that cannot print unsupported,
and a mount that wanders into the camera's view.  Only the last is worked out
here; the others are shared (cad-build).
"""

from __future__ import annotations

import numpy as np
from cad_build.checks import (  # noqa: F401
    cross_interferences,
    edge_counts,
    interferences,
    mesh_report,
    mesh_volume,
    overhangs,
    overlap_volume,
    print_mesh,
    read_stl,
    solid_problems,
    welded,
    write_stl,
)

from .render import tessellate


# ----------------------------------------------------------------------
# Camera
# ----------------------------------------------------------------------
def camera_clearance(lens, direction, parts) -> tuple[float, str]:
    """Smallest angle (degrees) between the lens axis and any mount point.

    ``parts`` are placed parts; the phone itself must not be among them.
    Returns that angle and the name of the part that comes closest.  The view
    is clear when the angle exceeds the lens's half field of view.
    """
    o = np.asarray(lens, float)
    d = np.asarray(direction, float)
    d /= np.linalg.norm(d)
    best, who = 180.0, ""
    for part in parts:
        v, t = tessellate(part.shape, 0.2, 0.3)
        pts = surface_points(v, t, spacing=3.0)
        rel = pts - o
        dist = np.linalg.norm(rel, axis=1)
        keep = dist > 1e-6
        cosang = (rel[keep] @ d) / dist[keep]
        ang = float(np.degrees(np.arccos(np.clip(cosang.max(), -1, 1))))
        if ang < best:
            best, who = ang, part.name
    return best, who


def surface_points(v: np.ndarray, t: np.ndarray, spacing: float) -> np.ndarray:
    """Points spread over a mesh no further apart than ``spacing``."""
    tri = v[t]
    edge = np.max(
        [
            np.linalg.norm(tri[:, 0] - tri[:, 1], axis=1),
            np.linalg.norm(tri[:, 1] - tri[:, 2], axis=1),
            np.linalg.norm(tri[:, 2] - tri[:, 0], axis=1),
        ],
        axis=0,
    )
    steps = np.maximum(np.ceil(edge / spacing).astype(int), 1)
    out = [v]
    for k in np.unique(steps):
        if k == 1:
            continue
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
        ok = (i + j) <= k
        bary = np.stack([i[ok] / k, j[ok] / k, 1 - (i[ok] + j[ok]) / k], axis=1)
        out.append(np.einsum("kb,tbc->tkc", bary, tri[steps == k]).reshape(-1, 3))
    return np.vstack(out)
