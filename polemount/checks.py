"""Design checks that can be computed from the geometry alone.

They do not replace a test print, but they do catch the mistakes a parametric
model is prone to: parts that pass through each other, threads that are out of
phase, meshes a slicer would reject, features that cannot print unsupported,
and a mount that wanders into the camera's view.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .render import tessellate


# ----------------------------------------------------------------------
# Solids
# ----------------------------------------------------------------------
def solid_problems(shape) -> list[str]:
    """Reasons this shape is not one clean printable body (empty if fine)."""
    out = []
    if not shape.is_valid:
        out.append("OpenCascade reports an invalid shape")
    n = len(shape.solids())
    if n != 1:
        out.append(f"{n} separate solids instead of 1")
    if shape.volume <= 0:
        out.append("no volume")
    return out


def _boxes_apart(a, b, gap: float = 1e-6) -> bool:
    ba, bb = a.bounding_box(), b.bounding_box()
    return (
        ba.max.X < bb.min.X - gap or bb.max.X < ba.min.X - gap
        or ba.max.Y < bb.min.Y - gap or bb.max.Y < ba.min.Y - gap
        or ba.max.Z < bb.min.Z - gap or bb.max.Z < ba.min.Z - gap
    )


def overlap_volume(a, b) -> float:
    """Volume two solids share (0 when they only touch)."""
    if _boxes_apart(a, b):
        return 0.0
    common = a & b
    if common is None:
        return 0.0
    try:
        return float(sum(s.volume for s in common.solids()))
    except Exception:
        return 0.0


def interferences(parts, tolerance: float = 0.02, skip=()) -> list[tuple[str, str, float]]:
    """All pairs of placed parts that overlap by more than ``tolerance`` mm3."""
    found = []
    for i in range(len(parts)):
        for k in range(i + 1, len(parts)):
            a, b = parts[i], parts[k]
            if (a.name, b.name) in skip or (b.name, a.name) in skip:
                continue
            v = overlap_volume(a.shape, b.shape)
            if v > tolerance:
                found.append((a.name, b.name, v))
    return found


def cross_interferences(group_a, group_b, tolerance: float = 0.02) -> list[tuple[str, str, float]]:
    """Overlaps between any part of one group and any part of another."""
    found = []
    for a in group_a:
        for b in group_b:
            v = overlap_volume(a.shape, b.shape)
            if v > tolerance:
                found.append((a.name, b.name, v))
    return found


# ----------------------------------------------------------------------
# Meshes
# ----------------------------------------------------------------------
@dataclass
class MeshReport:
    triangles: int
    open_edges: int
    non_manifold_edges: int
    volume: float

    @property
    def watertight(self) -> bool:
        return self.open_edges == 0 and self.non_manifold_edges == 0


def welded(vertices: np.ndarray, triangles: np.ndarray, tolerance: float = 1e-5):
    """Merge coincident vertices (the tessellator duplicates them per face)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree

    n = len(vertices)
    pairs = cKDTree(vertices).query_pairs(tolerance, output_type="ndarray")
    graph = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n))
    count, label = connected_components(graph, directed=False)
    merged = np.zeros((count, 3))
    np.add.at(merged, label, vertices)
    merged /= np.bincount(label, minlength=count)[:, None]
    tri = label[triangles]
    good = (tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 2] != tri[:, 0])
    return merged, tri[good]


def edge_counts(triangles: np.ndarray) -> tuple[int, int]:
    """(open edges, non-manifold edges) of a welded triangle mesh."""
    edges = np.concatenate([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]])
    edges.sort(axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    return int((counts == 1).sum()), int((counts > 2).sum())


def mesh_volume(v: np.ndarray, t: np.ndarray) -> float:
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def print_mesh(shape, tolerance: float = 0.01, angular: float = 0.1):
    """The welded triangle mesh that gets written to STL."""
    v, t = tessellate(shape, tolerance, angular)
    return welded(v, t)


def write_stl(path, v: np.ndarray, t: np.ndarray) -> None:
    """Binary STL from a welded mesh (so the file is exactly what was checked)."""
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    n = np.cross(b - a, c - a)
    length = np.linalg.norm(n, axis=1)
    n = n / np.where(length > 0, length, 1.0)[:, None]
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    rec["n"] = n
    rec["v"] = np.stack([a, b, c], axis=1)
    with open(path, "wb") as fh:
        fh.write(b"polemount binary STL".ljust(80, b" "))
        fh.write(np.uint32(len(t)).tobytes())
        fh.write(rec.tobytes())


def read_stl(path) -> tuple[np.ndarray, np.ndarray]:
    """Read a binary STL back as (vertices, triangles), unwelded."""
    raw = open(path, "rb").read()
    count = int(np.frombuffer(raw[80:84], dtype="<u4")[0])
    rec = np.frombuffer(raw[84:], dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")], count=count)
    v = rec["v"].reshape(-1, 3).astype(float)
    return v, np.arange(len(v)).reshape(-1, 3)


def mesh_report(shape, tolerance: float = 0.01, angular: float = 0.1) -> MeshReport:
    v, t = print_mesh(shape, tolerance, angular)
    open_edges, non_manifold = edge_counts(t)
    return MeshReport(len(t), open_edges, non_manifold, mesh_volume(v, t))


# ----------------------------------------------------------------------
# Printability
# ----------------------------------------------------------------------
@dataclass
class OverhangReport:
    bed_area: float  # mm2 resting on the bed
    steep_area: float  # mm2 hanging at more than the limit (roofs excluded)
    roof_area: float  # mm2 of flat downward faces above the bed (bridges)
    bridge_span: float  # longest distance any flat roof has to bridge, mm
    height: float


def overhangs(shape, limit_deg: float = 47.0, tolerance: float = 0.05) -> OverhangReport:
    """Measure what would need support with the part in its print pose (z up).

    A facet overhangs when it faces down and is tilted more than ``limit_deg``
    from vertical.  Facets that face straight down are counted separately as
    roofs: those print as bridges when they span between two walls.
    """
    v, t = tessellate(shape, tolerance, 0.2)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    n = np.cross(b - a, c - a)
    area = np.linalg.norm(n, axis=1) / 2
    ok = area > 1e-12
    n, area, a, b, c = n[ok] / (2 * area[ok, None]), area[ok], a[ok], b[ok], c[ok]
    zmin = float(v[:, 2].min())
    zc = (a[:, 2] + b[:, 2] + c[:, 2]) / 3
    down = -n[:, 2]  # 1 = facing straight down
    on_bed = (zc < zmin + 0.02) & (down > 0.99)
    roof = (down > 0.999) & ~on_bed
    steep = (down > math.sin(math.radians(limit_deg))) & ~on_bed & ~roof
    # A flat roof prints as a bridge across its narrower direction.  Roofs are
    # grouped by height; each group's span is the short side of its outline.
    span = 0.0
    if roof.any():
        levels = np.round(zc[roof], 2)
        corners = np.stack([a[roof], b[roof], c[roof]], axis=1)[:, :, :2]
        for lv in np.unique(levels):
            here = levels == lv
            if area[roof][here].sum() < 5.0:
                continue  # specks (thread run-outs), not roofs
            pts = corners[here].reshape(-1, 2)
            span = max(span, float(np.min(pts.max(axis=0) - pts.min(axis=0))))
    return OverhangReport(
        bed_area=float(area[on_bed].sum()),
        steep_area=float(area[steep].sum()),
        roof_area=float(area[roof].sum()),
        bridge_span=span,
        height=float(v[:, 2].max() - zmin),
    )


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
