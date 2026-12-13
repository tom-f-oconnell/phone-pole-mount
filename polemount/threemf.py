"""Write print plates as 3MF projects that PrusaSlicer opens with every part
already in place.

Only geometry and a few per-object settings are stored; you still pick your
own printer, print and filament profiles in PrusaSlicer, and everything the
objects do not set comes from those.  Identical parts are stored once with
several instances.
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import quoteattr

import numpy as np


@dataclass
class PlateObject:
    name: str
    vertices: np.ndarray  # (n, 3), part already oriented for printing, base at z=0
    triangles: np.ndarray  # (m, 3)
    #: one (x, y) offset per copy on the bed
    positions: list[tuple[float, float]]
    settings: dict[str, str] = field(default_factory=dict)


_CT = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="png" ContentType="image/png"/>
 <Default Extension="config" ContentType="text/xml"/>
</Types>
"""

_RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""


def _mesh_xml(v: np.ndarray, t: np.ndarray) -> str:
    out = ["   <mesh>\n    <vertices>\n"]
    out += [f'     <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>\n' for x, y, z in v]
    out.append("    </vertices>\n    <triangles>\n")
    out += [f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>\n' for a, b, c in t]
    out.append("    </triangles>\n   </mesh>\n")
    return "".join(out)


def write(path: Path, objects: list[PlateObject]) -> Path:
    model = [
        '<?xml version="1.0" encoding="UTF-8"?>\n',
        '<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
        'xmlns:slic3rpe="http://schemas.slic3r.org/3mf/2017/06">\n',
        ' <metadata name="slic3rpe:Version3mf">1</metadata>\n',
        " <resources>\n",
    ]
    for i, ob in enumerate(objects, start=1):
        model.append(f'  <object id="{i}" type="model">\n')
        model.append(_mesh_xml(ob.vertices, ob.triangles))
        model.append("  </object>\n")
    model.append(" </resources>\n <build>\n")
    for i, ob in enumerate(objects, start=1):
        for x, y in ob.positions:
            model.append(f'  <item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 {x:.4f} {y:.4f} 0" printable="1"/>\n')
    model.append(" </build>\n</model>\n")

    cfg = ['<?xml version="1.0" encoding="UTF-8"?>\n<config>\n']
    for i, ob in enumerate(objects, start=1):
        cfg.append(f' <object id="{i}" instances_count="{len(ob.positions)}">\n')
        cfg.append(f'  <metadata type="object" key="name" value={quoteattr(ob.name)}/>\n')
        for k, v in ob.settings.items():
            cfg.append(f'  <metadata type="object" key={quoteattr(k)} value={quoteattr(str(v))}/>\n')
        cfg.append(f'  <volume firstid="0" lastid="{len(ob.triangles) - 1}">\n')
        cfg.append(f'   <metadata type="volume" key="name" value={quoteattr(ob.name)}/>\n')
        cfg.append('   <metadata type="volume" key="volume_type" value="ModelPart"/>\n')
        cfg.append("  </volume>\n </object>\n")
    cfg.append("</config>\n")

    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CT)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("3D/3dmodel.model", "".join(model))
        z.writestr("Metadata/Slic3r_PE_model.config", "".join(cfg))
    return path
