# Are we rebuilding a robot to fix an empty space in a simulator?

## Why check this

The first 432 trial records are known. The new R104 and F104 designs
have initial successes on all three courses. None of the 144 M112
starts succeeded. We found that the spatial stress rig and the C++
forecaster both use a single box for the belly. On M112 the lowest
non-wheel part is a gear at an axle, 8.64 mm above the floor. Between
the axles the two long rails are at 16 mm. A solid box may snag on
something that would fit between the actual drive modules.

Keep the first study intact. This follow-up does not change the
released RoboBuilder simulator or any original verdict.

## Paired contact falsification

Change only collision geometry in the reduced spatial model.
Keep the original box for mass and inertia, disable its contacts,
add massless instances of the non-wheel shapes placed by the upstream
assembler, and retain both simulated wheelsets. Use the actual full
shape dimensions, including round shafts and gears. Verify mass,
body inertias and actuator parameters numerically. For all 432
first attempts repeat the same placement, supply, friction, timing,
programs, and endpoint. Check against the original first verdict and
film before reporting any change. Repeat at 0.5 ms for seed 117.
Recheck both named older deck cases with their first and suggested
replacement programs, even if the difference vanishes.

Record contacts between the old chassis box and terrain as well as
the nearest non-wheel part at the same pose. A point separated by
more than 1 mm from all these modeled parts is an unsupported proxy
contact. This is a numerical witness under two approximations.
Count both directions of verdict change. No hardware truth is available.
Do not assert that a physical robot crosses because a box disappeared.

## New mechanical transfer, reserved here

The M112 failure suggests an alternative to building a completely
different drive. Try retaining 27 of 31 stock pieces and exchanging
four complete wheels, if the arm predicts that a wheel change pays.
A related M112 wheel swap has passed a static assembly check. No
simulation of the new layouts or courses has been run.

Reserve two asymmetric small-motor frames made from the twin template.
SF104 extends only the front module by one stud. SR104 extends only
the rear. Preserve the actual supported studs and the same centred
battery. Each can take the original 43.2 mm wheel or the 62.64 mm
wheel. Keep the original lateral origins and orientation and move
all origins up by 9.72 mm with the large wheels. Count a wheel set
change as a full new chassis even though the rest is reused. Permit
only four matching wheels on two powered axles with the same ratio.
Screen catalogue alternatives for fit. Restrict comparative edits to
these two already stocked wheel types.

Submit five schedules per frame and wheel type, using the upstream
Ramp 1 gate and the same 25 mm start gap. The small wheels use the
same five level and brake pairs as M112. Large wheels use (7, 2.27),
(7, 2.55), (7, 2.84), (6, 2.95) and (6, 3.25). Keep every rejection.
Do not replace a rejected schedule. Only a frame with two or more
accepted small-wheel schedules can start. All arms use the same
deterministic compiler and budgets, one retry or a stop per failure.
The custom-course judge uses the part-based spatial model.

Three disjoint board families are withheld, including all runs,
poses and films. All start at height zero. Dimensions are in mm.

* `crown` rises linearly from 0 to H at X = 180, descends to zero at
  360 and stays flat to 445. H varies from 32 to 70.
* `sill` is level to 470 with a single transverse rounded threshold
  centred at 185, radius 9 to 20 mm. A 5 mm ridge sits at 365.
* `bench` rises to H at 225, continues flat to 300 and rises a further
  25 mm to X = 465. H ranges from 36 to 84.

For each family use 12 shuffled strata per column in the same scheme
as [the first plan](PLAN.md), seeded by `geometry-v1/` + family.
Draw the dimension H or radius first, then grip (0.60–1.04),
motor scale (0.74–1.16), delay (0–110 ms), drag (0.018–0.06) and
landing length (265–350 mm). Use three repeats 117, 283, 419, the
same start and orientation bounds and first-program cycling from the
first plan. Both chassis share each condition. Maximum 216 starts in
36 independent settings. Repeat the first seed at half step.

Freeze a policy before generating any of these new outcomes. Allow it
the drawing, part list and first failed camera track only. Use a
geometric clearance test to locate possible collisions, with a
motion-based timing estimate for the available schedules. Compare with
a direct adjacent program change, a timing-only choice with the same
camera, and a wheel change on every failure. Show rescue rate, failed
chassis, number of parts exchanged, tests, cost and whole-setting paired
uncertainty. No claim of an absolute minimum outside the supplied
library, or of physical transfer. Never pool the two studies.
