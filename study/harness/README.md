# An accepted crossing can still leave the platform

We ran the original task broker and filmed its simulator for two programs
on the **same Ridge 96 chassis**. Both crossed in the high-supply,
late-command condition. Only the second clip shows the robot still on
the plateau near the end of the five-second window. No physical trial
was conducted.

| Program | Nominal | 1 mm offset | Later commands by 50 ms | Extra supply and delay | Last stress frame after GO |
|---|---:|---:|---:|---:|---:|
| Original `d4` | 2.41 s | 2.41 s | 2.38 s | 2.09 s | 3.05 s |
| Revised `d0` | 2.37 s | 2.37 s | 2.37 s | 2.09 s | 7.05 s |

The first four times are the credited crossings. The last column is the
time of the last rendered frame. The strength factor of 1.11 scales motor
parameters. It is not an instruction to increase battery voltage.
The stress run delays commands after launch by a further 0.10 s.

The original normally lowers power at 2.24 s and asks for the brake at
3.03 s. Under stress its log stops after the change to level 3 at 2.38 s.
Its [side view](first-stress-overview-SIM.mp4) ends as the front wheels
leave the deck, before the delayed brake request at 3.13 s. The revision
holds full power and calls for braking at 2.49 s. Under the same stress
both motors log the brake at 2.62 s including model latency. Its
[side view](next-stress-overview-SIM.mp4) continues for another 4.43 s.

## Why can both pass?

The upstream straight-course [judge](../../robobuilder/core/obstacles.py#L1591)
allows success when the robot has reached the goal and subsequently
moves out of it. The reported time is the first goal time. When the
solver stops at the verdict, the resulting movie can end before the
brake event. A successful crossing is therefore insufficient evidence
of a five-second contained stop. The extension keeps the official
decision intact. See the [separate wheel-position plan](../CONTAINMENT_PLAN.md).

## What the test reproduced

The [frozen test](../HARNESS_PLAN.md) used the original `Task` and
`Broker`, the `brick-bench` client and the three official checks.
Each program received its own Cross task and one paid simulation slot.
The original broker kept matching validated, simulated and submitted
file hashes and required the offset and timing runs. We recorded both
plain views and their contact-sheet hashes. A separate probe applied
the same stress to both accepted programs. The extra trajectories are
outside the original task, with no change to the acceptance record.

The timing proposal came from the C++ demonstration's decoded camera
trace. The rendered MuJoCo videos were used for independent inspection.
The system drives a closed command vocabulary. This experiment did not
recreate a full proprietary model session or collect field feedback.

Use the [reproduction commands](../../docs/reproduce.md#original-broker-and-rendered-video)
or open `cameras/index.html` in the offline workbench. The player
synchronizes to the 20 Hz recordings, after a 0.5 s settling period.
Inspect the [full motor and camera records](results.json) and the
[original simulation run](https://github.com/nazeeh111/RoboBuilder/actions/runs/52387116194).
The videos are synthetic and distributed under [CC BY 4.0](../../LICENSE-DATA).
See the [credits](../../NOTICE.md).

## Which program held the platform?

The [wheel study](../CONTAINMENT_PLAN.md) locked its rule before the
[extended trajectories](https://github.com/nazeeh111/RoboBuilder/actions/runs/52392295891).
The two initial challenge videos were already known. The predeclared
selection used four settings on all twelve approved programs and saved
the choice before generating the separate checks. The engine continued
for ten seconds after GO even when the original goal decision arrived
earlier. Scoring used 501 samples at 100 Hz over five seconds from the
credited crossing.

The judge credited every one of the 48 screening trajectories.
Only 34 satisfied the extra wheel-support, braking and rest checks.
All twelve passed at nominal and lower supply, nine at the intermediate
setting, and only one at the fast setting. That one is the new default
Ridge 96 program, `pair-96-8x24-d0`.

| Condition | Supply factor | Extra delay | Offset | Original final margin | Revised final margin |
|---|---:|---:|---:|---:|---:|
| Nominal | 1 | 0 ms | 0 | 104.3 mm | 77.6 mm |
| Low | .945 | 30 ms | 0 | 71.8 mm | 19.4 mm |
| Intermediate | 1.06 | 75 ms | 0 | 14.8 mm | 78.8 mm |
| High | 1.11 | 100 ms | 0 | **−196.1 mm** | **11.7 mm** |
| Separate placement | 1 | 0 ms | +1 mm | 103.3 mm | 77.6 mm |
| Separate delay | 1 | 50 ms | 0 | 99.3 mm | 96.2 mm |
| Separate slower | .97 | 65 ms | −1 mm | 103.6 mm | 63.6 mm |
| Separate faster | 1.085 | 90 ms | +1 mm | **−208.8 mm** | **41.2 mm** |

Margins are distances of wheel centres from the closest plateau edge
during the final second. Negative distances show the extent of departure.
In the high case the original front centre first went past the far edge
at 2.92 s. Its brake fired at 3.165 s in the continued trajectory.
The revised program braked at 2.625 s and kept every centre supported.
The extra measurement reveals a stop failure hidden by a crossing score.
These are simulated outcomes on one ramp and one engine.

**Wheel centres are not the whole robot.** A 31.32 mm radius allows
approximately 20 mm of front tyre overhang at the high setting and
12 mm of rear overhang at the low setting. Do not claim full containment
or physical safety. The new program also passed fewer of the original
planar stress conditions, 33 of 64 compared with 37. Those trials use a
different stop approximation and include grip and power stalls. Treat
the 2.49 s recommendation as an inspection candidate, with real assembly
and braking untested.

[Wheel measurements for all 56 trajectories](containment.json) ·
[Replay instructions](../../docs/reproduce.md#check-wheel-support-after-goal-credit)

## Can a short roll predict when to brake?

A fixed schedule can brake too late on a faster robot and too early on
a slower one. We asked whether measuring the first half second of
travel on level ground could resolve that choice. The
[plan](../PREFLIGHT_PLAN.md) and [decision code](https://github.com/nazeeh111/RoboBuilder/commit/2c386378c1f02a06c799b8c05368e58d205404e0)
precede the [simulation](https://github.com/nazeeh111/RoboBuilder/actions/runs/52405679766).
The test used the unchanged simulator on Ridge 96. A common compiler
produced three programs. The additional 2.39 s schedule passed the plain,
lateral and delayed-command judge checks at 2.37 s each. No coding
model was called in this experiment.

The stricter endpoint keeps the support and rest rules above. It also
requires 3 mm beyond each tyre during the last second, approximating a
straight wheel by its radius and half-width and deducting the largest
recorded drift on any axis. The chassis, pitch, yaw and wiring still need
independent checks. All 48 new program and setting combinations earned
crossing credit. The fixed 2.49 s brake met the stricter criterion in
15 of 16 settings, 2.39 s in 14 and the original program in 13.

The controller learned a table from four earlier operating points.
It expected a measurement to be worth −0.067 units for the controlled
supply range and +1.15 in the wider range, after paying for the reading.
It therefore bought a reading only in the wider range. The actual supply,
offset, command delay and ramp result were hidden when choosing. All
decisions were saved before generating the new ramp results. The saved
decision digest begins `b6c8c63bdad6`.

| Decision | Strict stops | Failed chassis | Flat tests | Tests per stop | Total cost | Cost per stop | Utility |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed 2.49 s | 75/80 | 5 | 0 | 1.07 | 80 | 1.067 | 295 |
| Fitted without a reading | 70/80 | 10 | 0 | 1.14 | 80 | 1.143 | 270 |
| Always measure | 80/80 | 0 | 80 | 2.00 | 88 | 1.100 | 312 |
| Measure on expected gain | 80/80 | 0 | 40 | 1.50 | 84 | 1.050 | 316 |

These are 16 operating settings, eight per supply range, with five
repeated measurement errors per setting. All four policies crossed in
all 80 assignments. The five fixed-brake misses were **one setting**
repeated five times. Each assignment cost one unit for the chassis
and ramp test, plus 0.1 for each flat test. Utility credits five units
for each strict stop and subtracts all costs. The conditional policy
chose 2.39 s in 66 assignments and the original tapered program in 14.
Its narrowest estimated margin was 3.75 mm, only 0.75 mm above the
cutoff. Its 120 tests include all 40 extra measurements.

The paired 95% interval over 4,096 resamples of whole settings was
0 to +18.75 percentage points for success relative to the fixed brake.
It was −0.1875 to 0 for failed chassis per assignment and −0.0625 to
+0.89375 for utility. Against the fitted no-reading choice the success
interval was 0 to +31.25 points. Measuring conditionally matched always
measuring on every assignment and cost 0.025 to 0.075 fewer units per
assignment in the resamples. The cost advantage depends on how the
readings and missed stops are priced.

Two cases show why a single timing change is insufficient.

* In `uncertain-0` the fixed program had a clearance bound of −21.33 mm
  at the far edge. The 2.39 s schedule left 19.11 mm to spare.
* In `uncertain-5` braking at 2.39 s gave an estimated clearance of
  −13.24 mm at the near edge. The longer, tapered program left 82.20 mm to spare.
  At 6 mm sensor error, one draw gave 154.49 mm for 142.48 mm of actual
  simulated travel. The controller picked the wrong schedule.

At injected error levels of 0, 1.5, 3 and 6 mm, both sensing policies
achieved 80, 80, 80 and 79 strict stops respectively. The decision
model always assumed 1.5 mm. This small virtual experiment cannot
establish a physical saving or identify late command delays. Keep the
fixed program as the unpowered inspection candidate.

[Raw simulation measurements](preflight.json) ·
[All decisions, prices and uncertainty](value.json) ·
[Replay instructions](../../docs/reproduce.md#replay-the-measurement-choice)
