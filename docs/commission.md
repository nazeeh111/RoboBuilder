# Choose a drive from a ramp and a parts bin

Use this when you have a drawing but have yet to commit to a frame.
If the robot already failed on camera, [start with its video](wheel-camera.md).
For other obstacle types, use the [design guide](design.md).

## Try it without installing anything

1. [Download the repair desk](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/repair/RepairDesk.zip), extract it and open **index.html → Choose a build**. All six options use stock parts.
2. Select **Check stock**. Count whole wheel assemblies. Include installed parts. Enter the number available for each ID. Both drives need the same 31 pieces. Try removing one wheel. The card lists the shortfall and withholds the kit.
3. Under **Possible nominal angles**, leave every plausible panel checked. Measure the vertical rise from the floor at the ramp foot to the level landing. If also measuring the crest, use the **horizontal** distance from the foot to the start of the landing. The desk assumes at most 3 mm rise error and 4 mm distance error.
4. Choose **Save P88 + checks** or the equivalent P96 button. Read `DECISION.md`, keep `task.json` and `inventory.csv` with this job, then extract `kit.zip` and open `viewer.html` for the 3D sequence. The inner kit lists the original bin limits. The outer inventory holds your counts. **Kit only** gives the same inner archive. A request for a measurement or a stop gives checks only.

![Choosing a fixed brake after a 218 mm measurement, with the matching ramp drawn to scale](figures/choose.jpg)

## What the three examples mean

These are separate hinged-panel drawings with a 352 mm flat landing and rubber mat. The model snaps to physical increments. The displayed nominal angle and the realized angle can differ. Buttons enter an example rise and clear the optional crest distance.

| Example rise | Nominal and realized slope | Modeled rise and horizontal distance to crest | Starting without a frame |
|---|---|---|---|
| 179 mm | 22.4° → 22.25° | 179.2 and 430.691 mm | Stop. Every combination missed at least one hold or margin check. |
| 218 mm | 27.8° → 27.69° | 217.6 and 414.321 mm | P88 with a [fixed 2.75 s brake](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/repair/P88Fixed.zip). |
| 237 mm | 30.6° → 30.57° | 236.8 and 398.110 mm | P88 with the [camera brake](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/repair/P88.zip). |

If only the two steeper options are possible, one P88 camera plan clears
both screens. If the shallow one is possible too, the desk asks for
a reading. A 224 mm rise fits **none** of the three. Do not choose the
nearest entry. Use the new drawing procedure below.

**A design check can miss a failure.** At 218 mm the fixed timer wins
on simplicity. In [six later simulated settings](../study/motion/COMMISSION.md),
the fixed P88 met all criteria in three. The camera on the same P88
met them in five. In the two extra successes the camera left the
3.05 s brake alone. The camera also missed one stop. These later results
are outside the selector. To inspect the alternative, use **Wheel camera →
P88**. That tab shows a separate demonstration of the controller.

### What changes on the frame

Both use two L motors, four wheels, 31 stock pieces and 383.21 g of modeled
mass. No print is required. P88 has axle centres at X = +40 and −48 mm.
P96 uses +56 and −40 mm. The nominal gap is 25 mm and both motors use
channel 1A at level 6. The fixed program changes the brake by 300 ms.
The camera program installs 3.05 s and allows only a confirmed earlier
brake. [Check how a recording changes it](wheel-camera.md).

If starting with an intact original P88 or P96, match its `design.json`
under **Already have a P88 or P96?**. An eligible installed drive takes
priority. For example, the original P96 at 218 mm gets the camera without
moving any part. The file match identifies a drawing. Inspect the real
assembly separately. Leave power disconnected. Read `TEST.md` and the
[remaining bench checks](transfer.md).

## Rebuild the decision from a checkout

Use the [recorded runtime](reproduce.md) for the three deposited drawings.

```sh
python -m forge commission examples/landing.json --out out/Question
python -m forge commission examples/landing.json --rise-mm 218 \
  --out out/Fixed --zip out/Fixed.zip
python -m forge check-commission out/Fixed
python out/Fixed/kit/control.py --dry-run
python -m forge commission examples/landing.json --rise-mm 237 --out out/Camera
python -m forge check-commission out/Camera
```

For your actual counts, replace `examples/landing.json` with the path to
the desk's `task.json`. If you matched an installed drive, add
`--design` and the same original file. Alternatively supply `--inventory`
with a JSON object of part IDs and counts. Omitted IDs count as zero.
Use `--crest-mm` to enter the second measurement. Use fresh output paths.

The command line builds a new folder containing the exact request, trial
receipts, decision, checksums and, for a selected plan, an unpacked `kit/`
using your stock. If a different frame is needed it includes `CHANGE.md`.
`check-commission` accepts this folder. It repeats the choice and checks
the evidence and package contents. It does not operate a robot or rerun
the physics.

## Simulate a different drawing

Specify one to twelve distinct nominal angles in tenths of a degree
from 18° to 35°. List the possible panels explicitly. Set the error bounds
in millimetres. Each remaining panel costs 18 simulations with both
drives available. Allow enough in `budget` or narrow the set with a
measurement. The full Linux environment uses the original simulator,
software rendering and an isolated camera reader.

```sh
export MUJOCO_GL=glfw LIBGL_ALWAYS_SOFTWARE=1 OPENBLAS_NUM_THREADS=1
xvfb-run -a python -m forge commission examples/landing-new.json --simulate \
  --out out/FreshRamp --zip out/FreshRamp.zip
python -m forge check-commission out/FreshRamp
```

[The fourth drawing](../examples/landing-new.json) specifies 28.4°, a
224 mm rise and a 406 mm distance, each measurement within 2 mm. The
[Linux run](https://github.com/nazeeh111/RoboBuilder/actions/runs/53098465007)
chose **P96 with the camera** after 18 fresh simulations. The three checks
are the design evidence. There is no independent score for this new panel
and no physical trial. A different simulator or render can change the
answer. Preserve the original outputs when investigating a difference.
