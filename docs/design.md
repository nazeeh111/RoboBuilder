# From a parts bin to a package

## Inputs

Pass a JSON object with an upstream `bench`, integer `level` from 1 to 3 and `inventory`. A count dictionary is a hard limit. Omitted part IDs are unavailable. Use `"upstream"` for the original inventory. Unknown types, negative or fractional counts and counts above the catalogue are rejected. The withdrawn train motor stays unavailable. This is a stock subset model. It cannot certify a newly sourced part.

| Optional field | Interpretation |
|---|---|
| `max_parts` | Total piece ceiling, including flexible links, at most 400 |
| `max_mass_g` | Maximum simulated mass in whole grams |
| `budget` | Up to 300 distinct feasible candidate programs in the wheeled search, or candidate reviews in catalog mode |
| `scenarios` | 1 to 1024 numerical settings per screened program, including nominal |
| `seed` | Positive integer controlling the ordering and common perturbations |
| `objective` | `robust`, `light` or `fast`. Nominal and perturbation pass counts take priority in the wheeled search. |
| `exclude` | Exact candidate or family keys to suppress. In catalog mode use a submission key or source digest. |

The examples cover a [complete stock request](../examples/task.json), an [exactly sized bin](../examples/limited.json), a [wall](../examples/wall.json) and [stairs](../examples/stairs.json). The task is a structured physical specification. The CLI does not infer arbitrary new obstacle geometry from natural language.

## New design search

The search combines released development mechanisms with geometry-changing code. The two-motor generator changes beam lengths, relocates the two end modules with their bearings and pins, chooses tooth pairs at the same centre distance and generates a timed launch, cruise, taper and brake. A default search also admits a one-motor rear drive, a chain-synchronized chassis and a smaller twin drive when the stock permits. It does not look up held-out filmed hardware.

Each candidate is decoded into the original assembly format. The validator checks actual joints and interference. For example, the 80 mm wheelbase puts the motors 2.2 mm into the deck. The compiler excludes it. The 96 and 112 mm versions can be assembled in the model. A static gear fit can still stall in simulation.

The provisional screen in `native/terrain.cpp` uses a rigid body in the travel plane, wheel inertia, a torque–speed relationship, angular reaction, contact impulses with friction and a hinged plank when supported. Surface coordinates come from the original task. The C++ checks cover ramp, gap, gap-drop, wall, steps, bumps, bridge and seesaw. Use the library route for rope and U-turn. The projection loses yaw, individual left/right contacts, joint failure, flexible drive details and hinge motion of the ramp board. A two-wheel track can be too wide for the modelled bridge. A projection failure is not proof that every mechanism would fail.

For the two L-motor 8-to-24 drive, the effective wheel-speed multiplier 0.73 minimizes absolute time error on the Opus level-one ramp **simulation** over a 46-point grid. The reduced solver requires the complete projected body to stay on the landing for five seconds. It uses a stricter rear reference than the part origins of the official judge. The multiplier partly absorbs this difference. Never use the fit as a measured real motor constant. The solver uses projected contact velocities and semi-implicit time integration. It is not an exact RATTLE solver. Impulse peaks are step sensitive and unsuitable for load ratings.

The original stock recommendation (`d4`) passed 37 of 64 planar settings, the most of twelve programs that passed the original checks. The best 112 mm option passed 35. The [longer wheel-position test](../study/harness/README.md#which-program-held-the-platform) changed the recommendation to `d0`. It passed 33 planar settings but retained wheel support across all eight long-horizon checks. Neither sample estimates a field probability.

For the robust Ramp 1 request, `screen` and `design` include that exact program as a candidate within the stated budget, if permitted by the bin and exclusions. Its phase is −1. An exact hash and nominal C++ pass are required for this priority. The remaining proposals still use the ordinary generator. This is post-study selection. It has no effect on the frozen comparisons. Rebuild the initial program with `python -m forge build --variant ridge96-prior --out out/prior`. The default `build` produces the revised one.

The release includes `landing.json` for measured programs. It records the separate operating conditions, 100 Hz extrema, final wheel-centre positions and 10 Hz margin traces. Positive margins are distances to the nearest platform edge, without subtracting the tyre radius. A negative value means a centre has left the deck area. The four integration steps are 2, 1, 0.5 and 0.25 ms. The last three must pass with a crossing-time range within 50 ms and stop-position range within 20 mm. Run `python -m forge build --variant ridge112 --out out/long` for the longer model.

## Can the next part get into place?

![The right-hand 24-tooth gear staged in front of the axle](figures/insertion.png)

Both Ridge builds have a 29-piece installation screen. Pick a step, choose **Fit one piece** and drag the slider. The viewer hides later pieces and translates the selected solid on the actual approach axis. The endpoints in the assembly table are the seated origins. The direction is relative to the robot.

The screen checks each path against installed pieces, reversing a straight insertion. It uses the pinned oriented-box continuous separating-axis test with 0.2 mm removed per face. The simulator excludes pairs that already intersect at the seat. The extension only permits such exceptions for listed mates, checking pin holes, wheel axle bearings and the two implicit shaft holes explicitly. The saved list in checks.json names each exempt pair. Reversing the gear and wheel order blocks insertion 2.15 mm from the seat on both Ridge frames.

These are interference screens. They omit cables, insertion force, hand access, flex, real tooth phase and moulding tolerances. Verify all of those on an unpowered build. The library and printed reference sequences have no such sweep guarantee.

## Rope cable car

![Reference cable car with its chain paths](figures/rope.png)

Run `python -m forge build --variant rope --out out/RopeRetest`. The [unchanged author program](../examples/rope-retest.json) has 110 placed pieces and 66 additional chain links. Both loop guides follow the original external tangent and wrap lengths. The diagram spaces link centres along that route. It does not resolve individual tooth contact or chain elasticity. Nominal lengths are 1.60 mm short on each chain, inside the model's 2 mm allowance. Never force a fit. The 13 assembly stages include the drum grooves, battery supports, left motor and right idlers. The electrical receiver uses battL. Keep battR isolated.

All three individual records of the [authors’ redesign](../study/trials/README.md#rope-retest) show a crossing. The source command is forward on the M motor. Shaft orientation maps it to IR level −7. Its 16 s brake request follows a 5.099 s simulated crossing. Axial retention, battery support and safe stopping remain unresolved. The package enforces dry-only operation.

## Catalog mode

`python -m forge catalog examples/wall.json --out out/wall-check` is a separate post-study tool. It reads the published Cross, Print, Light and Fast files, rejects known exact failed submissions and filters by stock, mass, piece count, printable support and receiver compatibility. It compiles relative motor events to actual firing times, adds a terminal brake when possible, and tries the source and ±6% time changes within budget. Print permission is restricted to the individually verified wheel and unchanged submission. The current-rule MuJoCo judge must accept the **resulting bytes**. This route is not a held-out benchmark. Do not use its test designs as training inputs.

The catalog runs **after** evaluation. `search.json` records independent evidence for the source and the submitted proposal. It joins 73 gallery records with numbered trials, including two Wall designs missing from the gallery. Of the 75 distinct matches, 22 have only negative evidence. The catalog skips these exact failures and retains all known take numbers on mixed results. It does not count the gallery as another trial.

An edit to the program, part placement, wiring, print references or course loses the original label. Renaming the submission alone cannot suppress a failure. The robust ordering starts with sources with positive numbered trials and no recorded failures or known self-test reversal. Mixed records or a [self-test disagreement](../study/reference/README.md) sort after unknowns. Piece count breaks ties. The light and fast objectives continue to use mass and time. These preferences have not been tested on a new blinded set.

Stock library sequences follow the connectivity graph. They describe part poses and joint order. They do not prove an insertion path or validate cable routing. Packages from this route are dry-only. Spring-driven designs, multiple-channel layouts and some advanced mechanisms have no compatible player or general assembly procedure. The repository keeps the original upstream tools for those cases.

Using these source checks changed the first statically viable candidate on 13 levels. The survey covered all 197 distinct submitted files. At least one current-rule static, timed, stock-compatible proposal was found for 24 levels. The six gaps are ramp 2 and 3, gap 3, rope 3, seesaw 3 and wall 3. The survey does not exhaust every possible redesign. Recreate it with `python checks/catalog_matrix.py`. See [the coverage log](../study/catalog-coverage.json).

## Star 8 print path

![The submitted geometry of the Star 8 printed rotor assembly](figures/star8.png)

`python -m forge build --variant star8 --out out/star` uses the licensed Sonnet level-three steps reference. This is a separate retrieval example after testing, not a new held-out success. It needs 57 stock pieces plus four matching rotors. The original CAD source and motor part IDs override an inconsistent prose description. The wheel has eight spokes. The two drive motors are XL. The electrical mapping uses the box named `ballast` for receiver power.

The generator moves the 24 bore corners from the nominal 4.9 × 1.9 mm cross to 5 × 2 mm and rotates the printable mesh onto its broad face. It verifies the triangulated edge pairs, winding, size, volume and STL readback. The largest footprint is 246.583 × 246.583 mm, height 8 mm. The simulation retains nominal geometry. An independent CadQuery export and mesh check are in [the print run](https://github.com/nazeeh111/RoboBuilder/actions/runs/52235855785).

Establish fit on the actual printer and resolve the recorded axial-play, pinion-retention and short-lead warnings before considering powered work. The delivered rotor is untested PLA geometry. Support and tolerances require a real print. The package contains the relevant stair and fit-coupon files and a dry-only controller.
