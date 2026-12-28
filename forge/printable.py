"""Stock-independent, deterministic STL for the licensed eight-spoke wheel.

Convert only this pinned, explicitly inspected source. No downloaded CAD code is
executed. Retain the nominal mesh for simulation. Change only the axle interface
to the print-fit dimensions in robobuilder/agent_lib/bricks/printed.py.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import shutil
import struct
from zipfile import ZipFile

import numpy as np

from .io import ROOT, read, require, save, sha

WHEEL = "p3d_db8656e5a9"
PART = ROOT / "reference_results/printed_parts" / WHEEL
SPEC = PART / "spec.json"
DESIGN = ROOT / "reference_results/designs/sonnet-5.5/steps_L3/print.json"


def register():
    from robobuilder.printed import register as upstream_register

    require(
        sha(PART / "cad_script.py") == "b825253f71b7d53c6867a7c2d411d9ac628c247f55332e975480d4709115c03e",
        "unexpected source CAD revision",
    )
    doc = read(SPEC)
    require(
        doc["part_id"] == WHEEL and doc["report"]["ok"] and doc["copies"] == 4 and max(doc["size_mm"]) <= 256,
        "print exceeds benchmark rules",
    )
    return upstream_register(str(SPEC))


def geometry():
    with np.load(PART / f"{WHEEL}.npz", allow_pickle=False) as data:
        p = data["p"].astype(np.float64)
        f = data["i"].astype(np.int32)
    # Only the 12 corners at each end of the cross-shaped through bore move.
    inner = np.linalg.norm(p[:, [0, 2]], axis=1) < 5
    require(inner.sum() == 24, "unexpected bore topology")
    for axis in (0, 2):
        old = p[inner, axis]
        half = np.abs(old)
        require(np.all(np.isclose(half, 2.45) | np.isclose(half, 0.95)), "nominal bore drift")
        p[inner, axis] = np.sign(old) * np.where(half > 2, 2.50, 1.00)
    # +Y becomes +Z. The wide face lies parallel to the bed.
    v = np.column_stack((p[:, 0], -p[:, 2], p[:, 1] + 8.0))
    v[:, :2] -= v[:, :2].min(axis=0)
    return v, f


def check_mesh(vertices, faces):
    tri = vertices[faces]
    e = Counter((int(row[i]), int(row[(i + 1) % 3])) for row in faces for i in range(3))
    require(all(n == 1 and e[(b, a)] == 1 for (a, b), n in e.items()), "mesh has a boundary or reversed face")
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area2 = np.linalg.norm(cross, axis=1)
    require(np.min(area2) > 1e-9, "degenerate facet")
    extent = np.ptp(vertices, axis=0)
    require(
        np.allclose(extent, [246.583, 246.583, 8.0], atol=0.01) and vertices[:, 2].min() >= -1e-6,
        "unexpected print envelope",
    )
    vol = float((cross * tri[:, 0]).sum() / 6)
    require(vol > 0 and np.isfinite(vertices).all(), "invalid signed volume")
    return {
        "dimensions_mm": np.round(extent, 4).tolist(),
        "watertight_edges": True,
        "triangles": len(tri),
        "volume_mm3": round(vol, 3),
        "bore_mm": [5.0, 2.0],
        "copies": 4,
        "support_required": True,
        "physical_fit_tested": False,
    }


def encode_stl(path):
    v, f = geometry()
    report = check_mesh(v, f)
    with Path(path).open("wb") as stream:
        stream.write(b"RoboBuilder CC BY 4.0 - eight-spoke wheel, mm, fit compensated".ljust(80, b" "))
        stream.write(struct.pack("<I", len(f)))
        for t in v[f]:
            n = np.cross(t[1] - t[0], t[2] - t[0])
            stream.write(struct.pack("<12fH", *(n / np.linalg.norm(n)), *t.flatten(), 0))
    raw = Path(path).read_bytes()
    require(len(raw) == 84 + 50 * len(f), "incomplete STL")
    # Read the actual float32 file back, weld equal vertices and check orientation again.
    triples = np.array([struct.unpack_from("<12fH", raw, 84 + 50 * i)[3:12] for i in range(len(f))]).reshape(
        -1, 3
    )
    vv, ii = np.unique(triples, axis=0, return_inverse=True)
    final = check_mesh(vv, ii.reshape(-1, 3))
    require(abs(report["volume_mm3"] - final["volume_mm3"]) < 0.1, "STL round trip drift")
    return final


def course_files(bench, level, folder):
    folder = Path(folder)
    if bench not in ("bridge", "rope", "steps", "bumps", "seesaw", "u_turn"):
        return []
    names = []
    with ZipFile(ROOT / "real_world/course_parts.zip") as z:
        for entry in z.infolist():
            name = entry.filename
            if not name.startswith("print/") or not name.lower().endswith(".stl"):
                continue
            rel = Path(name).relative_to("print")
            require(not rel.is_absolute() and ".." not in rel.parts, "invalid archive path")
            sub = rel.parts[0]
            if sub == "fit_coupons":
                pass
            elif sub != ("bumps_tiles" if bench == "bumps" else bench):
                continue
            elif any(f"L{i}" in name for i in (1, 2, 3) if i != level):
                continue
            dest = folder / "course-parts" / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(z.read(entry))
            names.append(rel.as_posix())
    require(any("fit_coupons" not in p for p in names), "missing course geometry")
    shutil.copyfile(ROOT / "real_world/README.md", folder / "course-parts" / "COURSE.md")
    return names


def export(folder):
    register()
    out = Path(folder) / "print"
    out.mkdir(parents=True, exist_ok=True)
    report = encode_stl(out / "wheel.stl")
    report["nominal_mesh_sha256"] = sha(PART / (WHEEL + ".npz"))
    report["cad_sha256"] = sha(PART / "cad_script.py")
    save(out / "inspection.json", report)
    shutil.copyfile(SPEC, out / "nominal-spec.json")
    shutil.copyfile(PART / "cad_script.py", out / "cad_script.py")
    (out / "PRINT.md").write_text("""# Eight-spoke wheel

Use four copies of wheel.stl, in millimetres. The robot needs one wheel
on each of four axle ends. Print and check one before making the remaining
three. This is a candidate print, with no physical fit or strength test.

* One wheel occupies 246.6 × 246.6 × 8 mm. Confirm usable bed area,
  clips and skirt clearance in the slicer. Do not rescale the part.
* The axle runs vertically in the exported print pose. Support the thin
  spokes above the bed and inspect the first layer and the axle bore.
  Start with PLA and 0.2 mm layers. Check the fit coupon in course-parts.
  Measure mass and stiffness and record any deviations. Recheck the design
  if the effective geometry, material or mass changes.
* The nominal mesh has a 4.9 × 1.9 mm cross. The print STL opens only that
  cross to 5.0 × 2.0 mm per the upstream print settings. Keep the narrow
  and wide arms of the cross clear. Test free assembly and torque transfer.
* The frozen submission's prose refers to four spokes and L motors. Its
  CAD and identifiers specify eight spokes and XL motors. Follow the
  geometry and inventory. The two AAA boxes include one ballast mass.
  The electrical mapping powers the receiver from the nearer unit named
  ballast. Keep the farther box named battery electrically isolated.

The nominal CAD and specification are provided for traceability. Run the
upstream CadQuery exporter only from a trusted checkout. Course fixtures
have separate instructions in course-parts/COURSE.md. See NOTICE.md for
the attribution and CC BY 4.0 license.
""")
    return report
