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
