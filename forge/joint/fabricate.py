"""Build notes and scale templates for a screened position program.

Only eye centres are new. No structural part, bore or fastener rating can be
inferred from the planner's interface model. All drawings share one set of
segments in front-view millimetres. Up is positive in CAD and on the page.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from itertools import pairwise

from forge.io import digest, require

from .hardware import BASE_OFFSET, PITCH_Z, TOLERANCE
from .task import RAD


def _bill(rig, program):
    rows = program.verify(rig)
    used = Counter(e.code for e in program.eyes)
    stock = []

    def item(kind, name, count, amount, cost):
        require(0 <= amount <= count, f"insufficient {kind}")
        stock.append(
            {
                "kind": kind,
                "code": name,
                "available": count,
                "take": amount,
                "remaining": count - amount,
                "unit_cost": cost,
            }
        )

    for key, s in sorted(rig.stock.items()):
        item("spring", key, s.count, used[key], s.cost)
    item("eye kit", "fixed + moving post and captive fittings", rig.kits, len(rows), rig.mount_cost)
    item(
        "bridge",
        "outer spacer pair",
        int(rig.cap_height is not None),
        sum(e.raised for e in program.eyes),
        rig.extra_cost,
    )
    total = sum(x["unit_cost"] * x["take"] for x in stock)
    require(math.isclose(total, rig.price(program.eyes), abs_tol=1e-8), "inventory cost mismatch")
    for j, (r, e) in enumerate(zip(rows, program.eyes, strict=True), 1):
        spring = rig.stock[e.code]
        m = r["margins"]
        low = spring.free + m["tension_mm"]
        high = spring.free + spring.travel - m["extension_margin_mm"]
        # The same worst-case length as the geometric screen includes the
        # tolerance once. No pretension or unmodelled hook extension.
        force = spring.k * (high - spring.free) / 1000
        energy = force**2 / (2 * spring.k)

        def span(deg, e=e):
            return math.hypot(e.x - e.radius * math.sin(deg * RAD), e.y + e.radius * math.cos(deg * RAD))

        r.update(
            station=j,
            fixture_xy_mm=[e.x, e.y],
            arm_xy_mm=[0, -e.radius],
            span_start_mm=span(rig.relative_motion[0][1]),
            span_end_mm=span(rig.relative_motion[-1][1]),
            span_bounds_mm=[low, high],
            peak_N=force,
            energy_J=energy,
        )
    return {
        "program_sha256": digest(program.record()),
        "stock": stock,
        "stations": rows,
        "parts_cost": total,
        "budget": rig.max_cost,
        "envelope_deg": (rig.envelope / RAD).tolist(),
        "total_energy_upper_J": sum(r["energy_J"] for r in rows),
        "status": "Stock and model geometry only. No physical validation.",
    }


def _draw(rig, rows, member):
    """Return the front-view bounding box, datum geometry and numbered eye locations."""
    points = [r[member.lower() + "_xy_mm"] for r in rows]
    lines = []

    def mark(x, y, r, layer):
        lines.extend([(layer, x - r, y, x + r, y), (layer, x, y - r, x, y + r)])

    if member == "Fixture":
        x, y = rig.width / 2, rig.height / 2
        box = (-x, -y, x, y)
        corners = [(-x, -y), (x, -y), (x, y), (-x, y), (-x, -y)]
        lines.extend(("REFERENCE", *a, *b) for a, b in pairwise(corners))
        for a, b in corners[:4]:
            mark(math.copysign(x - 10, a), math.copysign(y - 10, b), 2, "REFERENCE")
    else:
        length = rig.link.bar * 1000
        box = (-30, -length, 30, 9)
        lines.extend([("REFERENCE", 0, 0, 0, -length), ("REFERENCE", -6, -length, 6, -length)])
    mark(0, 0, 6, "DATUM")
    lines.extend([("DATUM", -4, -4, 4, 4), ("DATUM", -4, 4, 4, -4)])
    for i, (x, y) in enumerate(points, 1):
        mark(x, y, 3, "EYE" + str(i))
        # One or two diamonds survive monochrome printing and distinguish
        # each spring without labels colliding with adjacent centre marks.
        for j in range(i):
            r = 3.5 + 1.2 * j
            corners = [(x - r, y), (x, y + r), (x + r, y), (x, y - r), (x - r, y)]
            lines.extend(("EYE" + str(i), *a, *b) for a, b in pairwise(corners))
    return box, lines, points


def _svg(member, key, box, lines):
    x0, y0, x1, y1 = box
    width = max(112.0, x1 - x0 + 20)
    height = y1 - y0 + 43
    dx = width / 2
    dy = y1 + 21
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}mm" height="{height:g}mm" viewBox="0 0 {width:g} {height:g}">',
        f"<title>{member} eye centres, front view in millimetres</title>",
        '<g font-family="sans-serif" fill="#11283b">',
        f'<text x="8" y="9" font-size="4.2" font-weight="bold">{member} / Front / 1:1</text>',
        f'<text x="8" y="15" font-size="3">+Y up   +X right   /   Centre marks only   /   {key}</text>',
        f'<text x="8" y="{height - 6:g}" font-size="3">50 mm   /   Diamonds count the station</text>',
        "</g>",
        f'<path d="M8 {height - 14:g}v4m0 -2h50m0 -2v4" fill="none" stroke="#11283b" stroke-width=".3"/>',
    ]
    for kind, ax, ay, bx, by in lines:
        color, stroke = {"REFERENCE": ("#718695", 0.18), "DATUM": ("#182839", 0.33)}.get(
            kind, ("#005991", 0.38)
        )
        out.append(
            f'<line class="{kind}" x1="{dx + ax:.6f}" y1="{dy - ay:.6f}" x2="{dx + bx:.6f}" y2="{dy - by:.6f}" stroke="{color}" stroke-width="{stroke}"/>'
        )
    return ("\n".join(out) + "\n</svg>\n").encode()


def _dxf(key, lines, points):
    """CAD origin at the pivot. Only the CENTRES layer contains new points."""
    pairs = []

    def emit(*values):
        pairs.extend(str(v) for v in values)

    emit(
        999,
        "Joint " + key + " / millimetres / locate only / no cutting profiles",
        0,
        "SECTION",
        2,
        "HEADER",
        9,
        "$ACADVER",
        1,
        "AC1015",
        9,
        "$INSUNITS",
        70,
        4,
        9,
        "$MEASUREMENT",
        70,
        1,
        0,
        "ENDSEC",
    )
    emit(0, "SECTION", 2, "ENTITIES")

    def start(kind, layer, index, x, y):
        emit(
            0,
            kind,
            5,
            f"{index + 256:X}",
            100,
            "AcDbEntity",
            8,
            layer,
            100,
            "AcDb" + kind.title(),
            10,
            x,
            20,
            y,
            30,
            0,
        )

    for i, (x, y) in enumerate(points):
        start("POINT", "CENTRES", i, x, y)
    for i, (layer, x, y, bx, by) in enumerate(lines, len(points)):
        start("LINE", layer, i, x, y)
        emit(11, bx, 21, by, 31, 0)
    emit(0, "ENDSEC", 0, "EOF")
    return ("\r\n".join(pairs) + "\r\n").encode("ascii")


def _tiles(member, key, box, lines):
    """A4 at true scale. A 12 mm overlap and paired registration Xs on each seam."""
    x0, y0, x1, y1 = box
    w, h = 180, 218
    sx, sy = w - 12, h - 12
    nx = 1 + max(0, math.ceil((x1 - x0 + 8 - w) / sx))
    ny = 1 + max(0, math.ceil((y1 - y0 + 8 - h) / sy))
    for row in range(ny):
        for col in range(nx):
            cx = (x0 + x1) / 2 + (col - (nx - 1) / 2) * sx
            cy = (y0 + y1) / 2 + ((ny - 1) / 2 - row) * sy
            out = ["2.8346456693 0 0 2.8346456693 0 0 cm"]

            def label(x, y, text, size=3.2, out=out):
                out.append(f"BT /F {size} Tf {x} {y} Td ({text}) Tj ET")

            label(
                15,
                272,
                f"{member}   /   Front   /   {key}        Row {row + 1} of {ny}    Column {col + 1} of {nx}",
                4,
            )
            label(
                15,
                265,
                "+Y up, +X right. Locate only. Match X marks across overlaps. Diamond count = station.",
            )
            label(
                15,
                22,
                "Actual size. Disable scaling. Both bars must measure 50 mm. Check coordinates before use.",
            )
            out.extend(
                [
                    ".3 w 15 31 m 65 31 l 15 29 m 15 33 l 65 29 m 65 33 l S",
                    "9 120 m 9 170 l 7 120 m 11 120 l 7 170 m 11 170 l S",
                    "q 15 40 180 218 re W n",
                ]
            )
            for kind, ax, ay, bx, by in lines:
                x, y = 105 - cx, 149 - cy
                style = ".4 G .18 w" if kind == "REFERENCE" else "0 G .35 w"
                out.append(f"{style} {x + ax:.6f} {y + ay:.6f} m {x + bx:.6f} {y + by:.6f} l S")
            out.append("Q .25 w")

            def cross(x, y, out=out):
                out.append(f"{x - 2} {y - 2} m {x + 2} {y + 2} l {x - 2} {y + 2} m {x + 2} {y - 2} l S")

            for x, ok in [(21, col > 0), (189, col + 1 < nx)]:
                if ok:
                    cross(x, 36)
                    cross(x, 261)
            for y, ok in [(46, row + 1 < ny), (252, row > 0)]:
                if ok:
                    cross(10, y)
                    cross(200, y)
            yield ("\n".join(out) + "\n").encode("ascii")


def _pdf(pages):
    """Minimal vector pages, deterministic without an external PDF dependency."""
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    records = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Count {len(pages)} /Kids [{kids}] >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for page in pages:
        n = len(records) + 2
        records.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.275591 841.889764] "
                f"/Resources << /Font << /F 3 0 R >> >> /Contents {n} 0 R >>"
            ).encode()
        )
        records.append(f"<< /Length {len(page)} >>\nstream\n".encode() + page + b"endstream")
    data = bytearray(b"%PDF-1.4\n")
    index = []
    for i, rec in enumerate(records, 1):
        index.append(len(data))
        data.extend(f"{i} 0 obj\n".encode() + rec + b"\nendobj\n")
    pos = len(data)
    count = 1 + len(records)
    data.extend(f"xref\n0 {count}\n0000000000 65535 f \n".encode())
    for offset in index:
        data.extend(f"{offset:010d} 00000 n \n".encode())
    data.extend(f"trailer\n<< /Size {count} /Root 1 0 R >>\nstartxref\n{pos}\n%%EOF\n".encode())
    return bytes(data)


def _assembly(rig, bill):
    key = bill["program_sha256"][:10]
    rows = bill["stations"]
    out = [
        f"# Joint {key} · assembly change",
        "",
        "Dry proposal for an existing fixture. The stock check uses declared counts. Verify actual parts, strength, guarding and installation access with the fixture owner before any work.",
        "",
        f"Keep the {rig.link.bar * 1000:g} mm arm ({rig.link.bar_mass * 1000:g} g), the {rig.link.mass * 1000:g} g payload at {rig.link.reach * 1000:g} mm and the installed drive.",
        "",
        f"**Added parts cost** · {bill['parts_cost']:g} of {rig.max_cost:g} in the supplied cost units. Labour, testing and metrology are separate.",
    ]
    if not rows:
        out.extend(
            [
                "",
                "Retain the existing unassisted geometry. No springs, drilling, spacers or new hardware. Verify the control proposal against Test-plan.md.",
            ]
        )
        return "\n".join(out) + "\n"
    out.extend(["", "| Item | Available | Use | Left | Unit cost |", "|---|---:|---:|---:|---:|"])
    out.extend(
        f"| {x['kind']} · {x['code']} | {x['available']} | {x['take']} | {x['remaining']} | {x['unit_cost']:g} |"
        for x in bill["stock"]
        if x["take"]
    )
    out.extend(
        [
            "",
            "## Before changing the fixture",
            "",
            f"1. Isolate the drive and support the arm and load independently. Verify zero energy. Start with no spring installed. Check the fixture is {rig.width} × {rig.height} mm and has {rig.depth_mm} mm free outboard.",
            "2. Face the joint from the spring side. Use the shaft centre as origin, +X right, +Y up and +Z toward you from the arm’s outboard face. Zero hangs down. Positive rotation swings a hanging arm right. The arm template uses its local zero even if the motion starts elsewhere.",
            "3. Print Templates.pdf at actual size on A4. Check both 50 mm bars on every sheet. Match each row and column at both seam X marks, then verify all coordinates independently. The SVG files are single sheets. In CAD use millimetres and only POINTs on CENTRES for new locations. Diamonds count the station. All outlines, pivot and edge marks are references.",
            "4. Check that the mounting system accepts these centres, that the four corner reference positions 10 mm in from each edge are flush, and that every load path is rated. Use existing compatible positions or an approved adapter. The templates specify centres only. Bore size, thread engagement, fastener torque, plate thickness and material require a separate mechanical drawing and review.",
            "",
            "## Matching stations",
            "",
            "| Station | Spring | Fixture X, Y mm | Arm X, Y mm | Both Z mm | Moving fitting g | Span at start → end mm |",
            "|---:|---|---:|---:|---:|---:|---:|",
        ]
    )
    for r in rows:
        e = r["placement"]
        out.append(
            f"| {r['station']} | {e['code']} | {e['x']}, {e['y']} | 0, {-e['radius']} | {r['plane_mm']} | {r['moving_mass_g']:g} | {r['span_start_mm']:.2f} → {r['span_end_mm']:.2f} |"
        )
    out.extend(
        [
            "",
            "Each kit must provide one fixed and one moving post, captive eyes, retention hardware and the specified standoff height. Keep both ends in the same plane. Confirm these dimensions and moving masses including fasteners.",
            "",
            "## Assembly order",
            "",
        ]
    )
    for r in rows:
        e = r["placement"]
        bridge = " Use the single bridge spacer pair on this station." if e["raised"] else ""
        out.append(
            f"{r['station']}. Fit station {r['station']} unloaded. Locate the fixed post at ({e['x']}, {e['y']}) mm. Centre the moving post {e['radius']} mm along the arm from the shaft. Set both eye centres at Z = {r['plane_mm']} mm.{bridge}"
        )
    n = len(rows)
    low, high = bill["envelope_deg"]
    out.extend(
        [
            f"{n + 1}. Verify the unpowered sweep in a supported mock-up with nonelastic sight lines and the actual post envelopes. Check over {low:g}° to {high:g}° in the drawing. Keep any physical motion inside permitted joint travel. Check cables, fasteners, payload and workpiece at each crossing. Stop for any interference.",
            f"{n + 2}. Have the fixture owner review spring capture, preload, retention and failure containment. Under an approved guarded procedure, install each spring between the matching station eyes in ascending station order. Check engagement and retainers after each station. Never stretch by hand or use the motor to install a spring.",
            f"{n + 3}. Recheck measured spans at the prescribed start and end poses against the table. Record the new mass and inspect the cable path and mechanical stops. For removal, isolate, support and use the approved release fixture in reverse order. Keep the arm supported until all stored load has been removed.",
            "",
            "## Check the interface",
            "",
            f"The planner allows {TOLERANCE:g} mm combined span error. Require springs and hooks within a 4 mm radial envelope, posts within 4.5 mm, an arm half-width at most 8.5 mm and a hub radius at most 12 mm. Keep payload and obstacles behind the spring stack. Verify the actual swept volumes and stack heights including retention hardware. Reject any mismatch.",
        ]
    )
    if any(r["placement"]["raised"] for r in rows):
        out.extend(
            [
                "",
                f"The bridge crosses the projected hub. Verify the axle and all caps end at or below Z = {rig.cap_height:g} mm. The outer spring centre plane is {BASE_OFFSET + PITCH_Z} mm. Recheck the vertical gap under deflection.",
            ]
        )
    out.extend(
        [
            "",
            "| Spring | Free mm | Rate N/m | Travel mm | Rated N | Screened span mm | Max N | Max J |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in rows:
        s = r["spring"]
        a, b = r["span_bounds_mm"]
        out.append(
            f"| {s['code']} | {s['free']:g} | {s['k']:g} | {s['travel']:g} | {s['rated']:g} | {a:.2f}–{b:.2f} | {r['peak_N']:.3f} | {r['energy_J']:.4f} |"
        )
    out.extend(
        [
            "",
            f"The sum of the individual spring energy bounds is {math.ceil(bill['total_energy_upper_J'] * 1000) / 1000:g} J in the model. Values assume linear springs, zero initial tension, massless coils and negligible hook friction. Compare measured force over the screened span and account for actual spring mass. Check each axle, bracket and post for combined loads, impact, fatigue and deflection. A passed numerical screen gives no structural rating.",
            "",
            "Proceed only through Test-plan.md.",
        ]
    )
    return "\n".join(out) + "\n"


def _plan(rig, program, key):
    feedback = (
        "Require 100 Hz shaft readback with the supplied trim law. Reject stale, missing or misaligned measurements."
        if program.integral
        else "The proposed setpoint stream uses no additional outer trim."
    )
    return f"""# Joint {key} · test plan

This is an untested proposal. No hardware operation is authorized here.

1. Compare the actual parts, mass properties and motion limits with Inventory.json and Assembly.md. Stop if any assumption differs. Independently verify the actuator, mounting and fixture ratings including temperature and continuous torque. Retain the original installation and command records for comparison.
2. Replay the program offline at 100 Hz. Check each commanded angle including trim against {rig.stroke[0] / RAD:g}° to {rig.stroke[1] / RAD:g}°, slew at most {rig.slew:g}°/s. {feedback} Recorded shaft positions are a separate signal.
3. A qualified operator must approve a guarded test cell, energy isolation, load catches, independent travel stops, approved speed and current limits, abort procedure and emergency stop before a powered trial. Verify those functions separately. Perform unloaded and reduced-energy checks under that procedure before any full-load trial. These checks do not count as task passes.
4. Stop the trial on unexpected contact, slack, motion outside {rig.limits[0] / RAD:g}° to {rig.limits[1] / RAD:g}°, loss of feedback, a loose fitting, excessive deflection or any instrument or load limit. Record every abort. Isolate, inspect and re-evaluate before retrying.
5. If authorized, compare the original and proposed setup over the same {rig.duration:g} s task under matched payload, workpiece and starting conditions. Alternate order across repeated trials. Log time-aligned target, actual commands, angle, speed, current, spring span and contacts. Use independent motion measurements fast enough to resolve peaks. Keep failures and missing data visible.
6. Check the entire measured run against the target. Require mean absolute error ≤ {rig.angle_deg:g}°, peak ≤ {rig.peak_deg:g}°, and from {rig.last:g} s through the end require error ≤ {rig.hold_deg:g}° and absolute speed ≤ {rig.speed_deg:g}°/s. Verify all required contacts, load limits, spring extension, force and clearance separately. Report trial counts, passes, false simulated passes, peak loads and departures from forecast. Reassess before generalizing to a new load or geometry.
"""


def fabrication(rig, program) -> dict[str, bytes]:
    """Export a verified hardware delta for a program already screened for the task."""
    bill = _bill(rig, program)
    key = bill["program_sha256"][:10]
    files = {
        "Inventory.json": (json.dumps(bill, sort_keys=True, indent=2, allow_nan=False) + "\n").encode(),
        "Assembly.md": _assembly(rig, bill).encode(),
        "Test-plan.md": _plan(rig, program, key).encode(),
    }
    if bill["stations"]:
        pages = []
        for member in ("Fixture", "Arm"):
            box, lines, points = _draw(rig, bill["stations"], member)
            files[member + ".svg"] = _svg(member, key, box, lines)
            files[member + ".dxf"] = _dxf(key, lines, points)
            pages.extend(_tiles(member, key, box, lines))
        files["Templates.pdf"] = _pdf(pages)
    return files
