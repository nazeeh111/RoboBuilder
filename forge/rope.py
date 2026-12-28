"""Assembly groups for the authors' exact Sonnet rope L1 redesign.

This deliberately keeps a historical case separate from newly proposed programs.
"""

from __future__ import annotations

from .io import ROOT, STUDY, read, require, sha

DESIGN = ROOT / "examples/rope-retest.json"
SOURCE = "loop/sonnet-5.5/rope_L1/redesign_design.json"


def verified_source():
    from .trials import source, rope_lineage

    record = source()["designs"][SOURCE]
    case = rope_lineage()
    proof = read(STUDY / "trials/retake.json")
    require(
        sha(DESIGN)
        == proof["verdict"]["sha256"]
        == record["design_sha256"]
        == case["redesign"]["design_sha256"],
        "wrong historical redesign",
    )
    require(case["redesign"]["file"] == SOURCE and case["current_judge"]["passed"], "unverified retest")
    return case


def sequence(stage):
    for side, word in (("L", "left"), ("R", "right")):
        stage(
            "Stack the " + word + " wall",
            f"Centre rows w{side}1 through w{side}6 above one another with studs up. Use six "
            "16-stud beams. Centre the two shorter beams above them on the same X centre. "
            "The lower rows carry the ground wheels.",
            "Check the wall is straight. Keep the end bearings clear.",
            " ".join(f"w{side}{i}" for i in range(1, 9)),
        )
        stage(
            "Cap and brace the " + word + " wall",
            "Add two plate layers, wq first and wp above. Put each long plate between its short "
            "end plates. Seat the top 16-stud beam. Pin the two vertical struts to the inner face "
            "at X = 40 and 56 mm. Use holes in rows 3 and 9 for the taller strut and 1 and 6 for the shorter.",
            "Both struts face the cord. Keep the top drum bearings free.",
            f"wq{side}a wq{side}b wq{side}c wp{side}a wp{side}b wp{side}c w{side}9 "
            f"strut{side} strutpin{side}3 strutpin{side}9 strutB{side} strutBpin{side}1 strutBpin{side}6",
        )
    stage(
        "Prepare the ground shafts",
        "Insert the four independent wheel shafts in row 2. Rear X = −8 mm uses six-stud shafts. "
        "Front X = 104 mm uses eight-stud shafts. Fit all four inner half bushes. Slide a 24-tooth "
        "sprocket onto each front axle on the outside of its wall. Leave the tyres off.",
        "The front sprocket centres sit 36.5 mm from the course centreline.",
        "gax_rL gin_rL gax_rR gin_rR gax_fL gin_fL cgg_L gax_fR gin_fR cgg_R",
    )
    stage(
        "Pin the battery supports",
        "Pin the rowL and rowR beams to the outside of the base walls, using the two pins on each side. "
        "Press a battery plate over each support while the wheel ends are still open.",
        "Keep both boxes off the robot. Inspect for peel at the narrow single-row connection.",
        "spinL-24 spinL24 rowL plateL spinR-24 spinR24 rowR plateR",
    )
    stage(
        "Build the cord drums",
        "Prepare each drum on its 16-stud axle before bringing the walls together. "
        "Place two pulleys side by side at Y = ±2 mm and two flanges at Y = ±10.5 mm. "
        "With the left wall supported, feed both axles into the top row, rear at X = 0 and front at 96 mm.",
        "Check that each pair of flanges forms a centred groove with no obstruction above the cord.",
        "hubax_r drum_r0 drum_r1 flange_r0 flange_r1 hubax_f drum_f0 drum_f1 flange_f0 flange_f1",
    )
    stage(
        "Close the gantry",
        "Slide the right wall onto both drum shafts. Centre the walls at Y = ±28 mm. "
        "Seat the first bridge across both top rails. Add the two raised motor supports, their "
        "top plates and finally the second bridge. Fit the rear left stop.",
        "The top shafts should remain parallel. Confirm that the receiver area is clear.",
        "bridge brkL brkR pqL pqR bridge2 hstop_rL",
    )
    stage(
        "Route both chains",
        "Place the 16-tooth upper sprockets on the front drum shaft, in line with the 24-tooth lower ones. "
        "Prepare two separate lengths of 33 links each. Route each loop in its own vertical plane "
        "around its two sprockets and close without twisting. Fit chains before outboard gears or wheels.",
        "Each chain is 1.60 mm shorter than its nominal pitch path. This is within the model’s 2 mm tolerance. Check free movement by hand. Do not force a tight loop.",
        "cgh_L cgh_R",
    )
    stage(
        "Couple the drums",
        "Fit three idler shafts in the right top row at X = 24, 48 and 72 mm with half bushes inside. "
        "Slide full bushes on these and the rear hub outside. Align the five 24-tooth gears on "
        "the right in one plane. The front gear sits directly outside its chain sprocket.",
        "Both drums turn together. Verify backlash at all four meshes.",
        "idax_24 idb_24 idax_48 idb_48 idax_72 idb_72 sp_trg_r sp_idg_24 sp_idg_48 sp_idg_72 "
        "trg_r idg_24 idg_48 idg_72 trg_f",
    )
    stage(
        "Install the left drive",
        "Slide the 40-tooth gear onto the left end of the front hub. Attach the M motor to the high bridge "
        "facing the left side. Insert the shaft into the motor, align the 24-tooth driver at Y = 45 mm "
        "and add the outer half bush.",
        "The original shaft lacks positive retention. Record axial play. Leave power disconnected.",
        "hubgear_f m_f mshaft_f mgear_f mbush_f",
    )
    stage(
        "Seat the wheels",
        "Mount the rear pair directly outside the walls and the front pair outside the chains. "
        "Finish each shaft with its outboard half bush. Verify end positions in the table.",
        "Check that both front wheels turn with the driven drums and the rear pair rolls freely.",
        "gw_rL gout_rL gw_rR gout_rR gw_fL gout_fL gw_fR gout_fR",
    )
    stage(
        "Check both boxes and receiver",
        "Dry fit one AAA box per side. Place the receiver on the lower bridge at X = 32 mm. "
        "The documented power source is battL. Keep battR electrically isolated. Route only the M motor "
        "to red output A. Do not energize this reference.",
        "Recheck shaft retention and box supports. Any structural or timing change requires a new judge run.",
        "battL battR rx",
    )
