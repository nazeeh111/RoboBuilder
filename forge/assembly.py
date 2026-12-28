"""Fabrication travelers for supported stock chassis. Part names follow design.json."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass

from robobuilder.core.parts import bom_items

from .io import require


@dataclass
class Step:
    title: str
    action: str
    check: str
    parts: list[str]


def sequence(design, family, report):
    parts = {p["name"]: p for p in design["parts"]}
    steps = []

    def stage(title, action, check, names):
        steps.append(Step(title, action, check, names.split()))

    if family == "pair":
        spacing = round(parts["axle_f"]["pos_mm"][0]*2)
        studs = spacing//8+2
        pitch = spacing//2-16
        stage("Set the motors",
              f"Place both L motors across the travel direction. Face both sockets to the robot’s right "
              f"(negative Y). Set their centres {2*pitch} mm apart, equally spaced about the origin.",
              "The lead ends stay accessible. Leave the battery disconnected.", "motor_f motor_r")
        stage("Insert the friction pins",
              "Put two pins in each end of each motor. Use the holes one stud either side of each output axis. "
              "Leave one half of every pin exposed for the beams.",
              "Four pins per motor. Both output sockets must be free.",
              "pin0 pin1 pin2 pin3 pin4 pin5 pin6 pin7")
        stage("Close the frame",
              f"With studs up, press both 1×{studs} beams onto the pins. Count holes from each end. "
              "Hole 1 takes the wheel axle, holes 2 and 4 take the pins and hole 3 aligns with the motor. "
              "The row_f beam goes on the socket side.",
              "Beam centres are 64 mm apart. No bowing. The two diagonals should match.", "row_f row_b")
        stage("Fit the pinions",
              "Feed each 3-stud shaft through hole 3 on the socket side and into the motor. "
              "Press on each pinion. Align its centre 8.2 mm outboard from that beam’s centreline.",
              "The pinions turn without rubbing the beams. Keep the axles captive.", "shaft_f shaft_r pinion_f pinion_r")
        stage("Mesh the drive gears",
              f"Slide one 16-stud axle through the end holes at each end. The axle centres are {spacing} mm apart. "
              "Centre both shafts at Y = −8 mm. Fit both wheel gears on the socket side, in line with the pinions.",
              "Gear centres are 16 mm apart. Mesh both pairs with slight backlash.", "axle_f axle_r gear_f gear_r")
        stage("Mount the wheels",
              "Fit the right pair outside the gears, then the left pair reversed on their axles. "
              "Use the wheel origins in the placement table. Avoid squeezing gears against beams.",
              "All four tyres touch a flat surface. Turn each axle gently and check clearance through a revolution.",
              "wheel_fr wheel_rr wheel_fl wheel_rl")
        stage("Bridge the rails",
              "Centre one four-stud spacer on each beam. Bridge them with the 4×10 plate, long dimension across "
              "the chassis, centred at X = 0 and Y = −8 mm.",
              "Seat both rows of four studs under the deck. Route leads clear of wheels.", "sp_row_f sp_row_b deck")
    elif family in ("chain", "comet", "twin"):
        chain = family == "chain"
        twin = family == "twin"
        rails = "rail_l rail_r" + (" rail_li rail_ri" if chain else "")
        stage("Set the rails",
              "Align the long beams lengthwise, studs up. Use the Y offsets in the placement table. "
              "Keep them parallel on a flat temporary jig.",
              "Align the axle holes before locking the frame.", rails)
        if twin:
            stage("Build the end saddles",
                  "Attach the two underplates to the beams and install the short filler beams "
                  "between the rails directly above each plate.",
                  "Four holes align across each end.",
                  "rear_under rear_fill0 rear_fill1 front_under front_fill0 front_fill1")
        stage("Seat the axles",
              "Feed the two axles through all aligned holes. Slide the bushes onto the outer faces of the rails. "
              "Position the rear drive gear on the left.",
              "Leave rotational clearance at each bush.",
              "front_axle rear_axle rear_gear "+("front_gear front_bush_l front_bush_r rear_bush_l rear_bush_r"
                   if twin else "bush_frontl bush_frontr bush_rearl bush_rearr" if chain else "rb1 rb2 fb1 fb2"))
        if chain:
            stage("Synchronize the axles",
                  "Place the two 24-tooth sprockets on the right, in the Y = −28 mm plane. "
                  "Route 45 links of type 3711 around them and close the loop.",
                  "Rotate by hand to check for binding or skipping. The viewer shows sprockets only.",
                  "chain_rear chain_front")
        stage("Mount the drive",
              "Fit each motor above its axle, output to the left. Install its shaft, small gear and any end bush. "
              "Align the pinion and 24-tooth wheel gear.",
              "Check tooth clearance and shaft retention before fitting wheels.",
              "rear_motor rear_shaft rear_pinion rear_shaftbush0 front_motor front_shaft front_pinion front_shaftbush0"
              if twin else "motor shaft pinion" if chain else "motor motor_shaft pinion sbush")
        stage("Fit the wheels",
              "Slide a wheel onto each end. Use the table for hub origin and orientation. Leave gears free to turn.",
              "All four tyres contact a flat surface. No rubbing.",
              " ".join(n for n in parts if "wheel" in n))
        stage("Fit the deck",
              "Use the plate to tie the two sides together. Match its exact X offset and press down evenly.",
              "Keep leads off the drive gears.", "deck")
    else:
        raise ValueError("unsupported assembly sequence")
    stage("Seat the battery",
          "With power off, place the AAA box on the deck at the listed yaw. "
          "Keep its connector, switch and cable path accessible.",
          "The box sits flat and cannot rock. Do not use a lead to retain it.", "battery")
    stage("Install the receiver",
          "Attach the receiver to the battery box. Keep its optical window clear. Connect receiver power with "
          "the box off and plug each motor into the output listed in Wiring.",
          "Dry-run the program. Check both wheel directions with the robot supported before any course trial.",
          "receiver")
    consumed = [n for s in steps for n in s.parts]
    require(Counter(consumed) == Counter(parts.keys()), "each placed part must appear exactly once")
    require(len(parts) == len(design["parts"]), "ambiguous instance names")
    count = Counter(unit for p in parts.values() for unit in bom_items(p["part"]))
    for chain in design.get("chains", []):
        count["3711"] += chain["links"]
    require(dict(count) == report["bom"], "assembly and inventory disagree")
    result = []
    placed = set()
    for i, step in enumerate(steps, 1):
        placed.update(step.parts)
        now = [c for c in design["connections"] if c["child"] in placed and c["parent"] in placed
               and (c["child"] in step.parts or c["parent"] in step.parts)]
        result.append({"number":i, **asdict(step), "joins":now})
    require(sum(len(s["joins"]) for s in result) == len(design["connections"]), "unassigned joint")
    return result
