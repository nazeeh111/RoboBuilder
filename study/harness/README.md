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
