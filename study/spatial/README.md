# When the physics engine changes

**The simpler controller without the extra sensor solved as many or more
virtual tasks and left fewer unsuccessful chassis in all three settings.**
The same latent scenarios were replayed on the same Linux coding runtime
with the same first proposal in each arm. Changing the engine changes
the synthetic outcomes. It does not provide a second physical sample.

## Rig and controls

The C++ screen has planar contact and rolling motion. The [spatial
rig](../../checks/spatial.py) builds a separate MuJoCo 3.12.0 scene with a
free chassis, two hinged wheelsets, four cylindrical tyres and two
force-limited drives. The scene includes the start board, a fixed ramp and
a finite goal platform. Total mass and the centre of mass follow the
inventory. The engine tests different lateral offsets and yaw. Both
models share geometric inputs, an effective speed factor, the same
controller timing and synthetic grip, power, drag, lip, delay and deck
length settings. This check is sensitive to solver assumptions, lateral
motion and geometric approximations jointly. It cannot isolate the effect
of adding a dimension.

The spatial rig integrates at 1 ms and tests containment every 25 ms.
Stepping also stops at exact discrete command events. The camera retains
200 pixels per metre at 8 Hz. A pass requires the rear past the goal,
landing height and remaining on the platform for five seconds. A tyre
leaving the board, falling, tipping, overshooting, rolling back or stalling
fails. The contact model omits compliant brick joints, gear tooth separation,
cable snags, actual battery discharge and deformable tyres. Its endpoint
is stricter than the official crossing. See the [nominal checks](https://github.com/nazeeh111/RoboBuilder/actions/runs/52311359028)
and [MuJoCo contact model](https://mujoco.readthedocs.io/en/stable/modeling.html#contact).
At nominal settings Ridge 96 reached the goal in 2.55 s and held. Without
motor power it made no progress.

Before the new runs we froze the [study](../SPATIAL_PLAN.md) and retained
the unmodified official three-trajectory check for each candidate. The
comparison uses the previous 60 synthetic conditions and all 12 eligible
programs, followed by the original bounded Qwen3 coding procedure. Answers
are only reused on identical prompt, grammar, model, arguments and seed.
Each arm pays logical calls even when cached. The control receives the
official verdict and a failed-attempt indication. The other arms receive
the measured virtual camera features after the first attempt.

## Different predictions

| Planar result | 3D pass, 1 ms | 3D failure, 1 ms | 3D pass, 0.5 ms | 3D failure, 0.5 ms |
|---|---:|---:|---:|---:|
| Pass | 236 | 42 | 242 | 36 |
| Fail | 12 | 430 | 12 | 430 |

The original spatial sweep had 248 passes, 370 stalls and 102 overruns.
The engines disagreed on 54 / 720 outcomes or 7.5%. A paired bootstrap of
the 12 operating cells puts the 95% interval at 1.1% to 15.8%. The net
change in predicted success was −4.2 points with interval −12.1 to +1.7.
The maximum lateral excursion was 34.3 mm and maximum roll was 4.76°.
There were no lateral-edge failures. These disagreements are not physical
false passes.

## Did a reading prevent waste?

| Rig | Policy | Solved / 60 | Failed tries / tries | Wasted / built chassis | Readings | Cost |
|---|---|---:|---:|---:|---:|---:|
| Planar | Control | 27 | 68 / 95 | 33 / 60 | 0 | 67.0 |
| Planar | Direct | 27 | 68 / 95 | 33 / 60 | 0 | 67.0 |
| Planar | Active | 29 | 61 / 90 | 43 / 72 | 18 | 77.4 |
| Planar | Conditional | 29 | 63 / 92 | 43 / 72 | 24 | 78.4 |
| Planar | Conditional without reading | 29 | 65 / 94 | 32 / 61 | 0 | 67.6 |
| Spatial, 1 ms | Control | 23 | 79 / 102 | 37 / 60 | 0 | 68.4 |
| Spatial, 1 ms | Direct | 22 | 80 / 102 | 38 / 60 | 0 | 68.4 |
| Spatial, 1 ms | Active | 27 | 67 / 94 | 45 / 72 | 23 | 78.7 |
| Spatial, 1 ms | Conditional | 26 | 69 / 95 | 45 / 71 | 31 | 78.9 |
| Spatial, 1 ms | Conditional without reading | 27 | 71 / 98 | 35 / 62 | 0 | 69.2 |
| Spatial, 0.5 ms | Control | 23 | 78 / 101 | 37 / 60 | 0 | 68.2 |
| Spatial, 0.5 ms | Direct | 22 | 79 / 101 | 38 / 60 | 0 | 68.2 |
| Spatial, 0.5 ms | Active | 27 | 67 / 94 | 45 / 72 | 23 | 78.7 |
| Spatial, 0.5 ms | Conditional | 26 | 67 / 93 | 45 / 71 | 30 | 78.4 |
| Spatial, 0.5 ms | Conditional without reading | 27 | 71 / 98 | 34 / 61 | 0 | 68.4 |

The post-failure conditional policy has access to an optional synthetic
grip or speed measurement. Its ablation observes the same failure and
camera cue but cannot buy an extra reading. Each measurement costs 0.1,
an attempt 0.2 and a new chassis 0.8.

In the spatial 1 ms run, the conditional policy used 31 readings and
changed its eligible list 28 times. The compiler allowed a single
continuation 30 times. **All 11 second chassis** were spent in settings
where no approved option could cross. Those facts can only be checked
retrospectively using a complete virtual trial bank. The planar equivalent
wasted 11 extra chassis in similarly infeasible cases. This suggests
testing agreement across engines before trusting the value of a
measurement. [Subsequent protocol](../AGREEMENT_PLAN.md)

Conditional minus direct success on the spatial rig was +6.7 points
with a paired 95% interval from 0 to +16.7. Unsuccessful chassis per
task rose by .117 with interval −.100 to +.350. Conditional minus
no-reading success was −1.7 points, interval −5.0 to 0. The change in
unsuccessful chassis was +.167 per task, interval 0 to +.367. The
smaller count of failed tries does not justify a fabrication claim.

## Step-size dependence

The initial half-step sample changed three verdicts out of 144, all in
cell 6. We [specified a full rerun](../SPATIAL_REFINEMENT.md) and kept both
runs. Comparing all 720 outcomes, 10 failures became passes and 4 passes
became failures when the step was halved. **Fourteen** results changed,
a net gain of six. Thirteen changes occurred in cell 6. At 0.5 ms the
results were 254 passes, 363 stalls and 103 overruns. At 0.25 ms, the
144-case check changed no further verdicts, but did change three camera
categories and 15 approach frames. This limited check does not prove
convergence. Timing and force sensitivity still require bench measurements.

[Planar ledger](../linux/rescue.json) · [1 ms ledger](report.json) ·
[0.5 ms ledger](refined/report.json) · [Step pairs](refined/sensitivity.json)
· [Original clean run](https://github.com/nazeeh111/RoboBuilder/actions/runs/52312689750)
· [Finer clean run](https://github.com/nazeeh111/RoboBuilder/actions/runs/52318145712)
