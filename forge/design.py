"""Compile stock part and motor programs. The upstream validator owns assembly legality."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from robobuilder import courses, real
from robobuilder.core.design import Design
from robobuilder.core.parts import WITHDRAWN_IDS, bom_items, owned_inventory
from robobuilder.validate import validate

from .io import ROOT, digest, read, require, save, sha

FAMILIES = ("pair", "twin", "comet", "chain")
GEARS = {"8:24": ("10928", "3648"), "12:20": ("32270", "32269"), "16:16": ("94925", "94925")}


@dataclass(frozen=True)
class Build:
    family: str
    wheelbase_mm: int
    gears: str

    @property
    def key(self):
        return f"{self.family}-{self.wheelbase_mm}-{self.gears.replace(':', 'x')}"

    def compile(self):
        require(self.family in FAMILIES and self.gears in GEARS, "unknown grammar production")
        path = ROOT / "examples" / (self.family + ".json")
        design = read(path)
        standard = {"pair": 96, "twin": 96, "chain": 104, "comet": 64}[self.family]
        adjustable = self.family == "pair" and self.wheelbase_mm in (80, 96, 112)
        require(adjustable or self.wheelbase_mm == standard, "unsupported axle placement")
        if self.gears == "8:24" and self.wheelbase_mm == standard:
            return design
        require(self.family == "pair", "new gear pairs require coaxial row bearings")
        pinion, wheel = GEARS[self.gears]
        offset = (self.wheelbase_mm - standard) / 2
        beam = {80: "3895", 96: "32018", 112: "3703"}[self.wheelbase_mm]
        for p in design["parts"]:
            # Re-place each end module as a unit to preserve axle-to-pinion pitch.
            x = p["pos_mm"][0]
            if x:
                p["pos_mm"][0] += offset if x > 0 else -offset
            p["part"] = {"32018": beam, "10928": pinion, "3648": wheel}.get(p["part"], p["part"])
        design["name"] = self.key
        design["description"] = (
            f"Two L motors on pinned rows, {self.wheelbase_mm} mm axle spacing, "
            f"{self.gears} tooth pairs, four driven tyres."
        )
        return design


def grammar():
    for spacing in (96, 112):
        for teeth in GEARS:
            yield Build("pair", spacing, teeth)
    for key, spacing in (("twin", 96), ("chain", 104), ("comet", 64)):
        yield Build(key, spacing, "8:24")


def schedule(stop_s, launch=7, boost_s=0.2):
    require(launch in range(1, 8) and 0.11 <= stop_s <= 60, "unsafe program duration or level")
    commands = [{"t": 0, "motor": "all", "level": launch}]
    if launch < 7:
        require(0.10 <= boost_s <= stop_s - 0.1, "boost overlaps brake")
        commands.append({"t": round(boost_s, 2), "motor": "all", "level": 7})
    commands.append({"t": round(stop_s, 2), "motor": "all", "level": "brake"})
    return commands


def check_input(request):
    require(
        isinstance(request, dict)
        and set(request)
        <= {
            "bench",
            "level",
            "inventory",
            "max_parts",
            "max_mass_g",
            "objective",
            "seed",
            "budget",
            "scenarios",
            "exclude",
        },
        "unknown task field",
    )
    require(request.get("bench") in courses.BENCHES, "unknown course")
    require(type(request.get("level")) is int, "level must be an integer")
    courses.check(request["bench"], request["level"])
    catalog = owned_inventory()
    stock = request.get("inventory")
    require(stock == "upstream" or isinstance(stock, dict), "supply inventory counts or 'upstream'")
    if stock == "upstream":
        stock = catalog
    stock = dict(stock)
    for k, v in stock.items():
        require(
            k in catalog and type(v) is int and 0 <= v <= catalog[k],
            f"stock {k} must be a non-negative subset of the original inventory",
        )
    for k in WITHDRAWN_IDS:
        if k in stock:
            stock[k] = 0
    out = dict(
        max_parts=400, max_mass_g=3000, objective="robust", seed=117, budget=24, scenarios=12, exclude=[]
    )
    out.update(request)
    out["inventory"] = dict(stock)
    for field, limit in (
        ("max_parts", 400),
        ("max_mass_g", 10000),
        ("seed", 2**31 - 1),
        ("budget", 300),
        ("scenarios", 1024),
    ):
        require(type(out[field]) is int and 1 <= out[field] <= limit, f"invalid {field}")
    require(out["objective"] in ("robust", "light", "fast"), "unknown objective")
    require(
        isinstance(out["exclude"], list) and all(isinstance(k, str) for k in out["exclude"]),
        "exclude expects candidate IDs",
    )
    return out


def bill(design):
    used = Counter()
    for item, count in design.bom().items():
        for unit in bom_items(item):
            used[unit] += count
    return dict(sorted(used.items()))


def inspect(path, request):
    """Fail closed on critical findings, depleted inventory, invalid timing or unreachable wiring."""
    path = str(path)
    task = check_input(request)
    d = Design.load(path)
    inventory = bill(d)
    if any(pid.startswith("p3d_") for pid in inventory):
        from .printable import DESIGN, WHEEL

        require(sha(path) == sha(DESIGN), "print permission applies only to the checked stair reference")
        task["inventory"][WHEEL] = 4
    shortage = {
        item: n - task["inventory"].get(item, 0)
        for item, n in inventory.items()
        if n > task["inventory"].get(item, 0)
    }
    warnings, errors = [], []
    if shortage:
        errors.append(f"shortage {shortage}")
    v = validate(path, task["bench"], task["level"])
    errors.extend(v["errors"] + v["review"]["critical"])
    warnings.extend(v["warnings"] + v["review"]["warnings"])
    if sum(inventory.values()) > task["max_parts"]:
        errors.append("part ceiling")
    if (v["stats"].get("mass_g") or float("inf")) > task["max_mass_g"]:
        errors.append("mass ceiling")
    wiring = None
    if v["ok"] and not v["review"]["critical"]:
        wiring = real.schedule(path, task["bench"], task["level"])
        raw = read(path)
        prog = raw.get("motor_program") or []
        log = real.run_program(prog, wiring["time_limit_s"])
        if len(log) != len(prog) or any(
            "t" not in c or abs(c["t"] - e["t"]) > 1e-6 for c, e in zip(prog, log)
        ):
            errors.append("unreachable or retimed command")
        if (
            not wiring["ir"]
            or wiring["box_direct"]
            or any(m.get("unused") for m in wiring["motors"])
            or wiring["receivers"] > inventory.get("58123c01", 0)
        ):
            errors.append("each motor must have an available receiver channel")
        if wiring["receivers"] != 1 or any(c["ch"] != 1 for c in wiring["ir"]):
            errors.append("standalone player supports only one receiver on channel 1")
        if wiring["ir"] and (wiring["ir"][0]["t"] != 0 or wiring["ir"][-1]["t"] > 60):
            errors.append("player requires a launch at zero and braking within 60 seconds")
        for m in wiring["motors"]:
            ir = [c for c in wiring["ir"] if c["ch"] == m.get("channel")]
            if not ir or ir[-1][m["output"]] != "brake":
                errors.append(f"{m['motor']} lacks terminal brake")
    return {
        "ok": not errors and v["ok"],
        "errors": errors,
        "warnings": warnings,
        "bom": inventory,
        "stats": v["stats"],
        "schedule": wiring,
        "design_sha256": sha(path),
        "stock_digest": digest(task["inventory"]),
    }


def draft(build, program, gap_mm, path):
    design = build.compile()
    if program is not None:
        design["motor_program"] = program
    if gap_mm is not None:
        design["start_gap_mm"] = gap_mm
    original = ROOT / "examples" / (build.family + ".json")
    if original.exists() and read(original) == design:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(original.read_bytes())
        return path
    return save(path, design)
