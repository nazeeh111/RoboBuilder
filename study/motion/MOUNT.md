# When a wheel exchange changes the meaning of a hold

**The planned endpoint rejected the wheel rule.** It rescued 7 of 56
failed simulations. Watching the original wheels rescued 16. A
separate diagnostic found that a seated small wheel could never
reach the height required by the original measurement. Keep this
negative result alongside the new one.

[Plan](MOUNT_PLAN.md) · [Height check](WHEEL_HEIGHT.md) · [First starts](mount-first.json) · [Restarts](mount-retry.json) · [CSV](mount.csv) · [Results](mount-results.json)

## The intervention

Use the related two-M-motor layouts D112 and SF104 with 31 parts on
six new ramp drawings, 36 shared settings. Keep all failures, including
simulated joint releases. Each method has at most one retry and one
hardware alteration. The conditional rule watches the original wheels
on a detected crossing and compares a smaller set after timeout. It
abstains on an unusable view. A timeout alone cannot distinguish a
broken joint, a stall and a poor view.

The exchange keeps 27 pieces, the axle centres in plan, and the gears.
It replaces all four 32020c01 assemblies with 56145c01 and changes the
drive to level 7. The fixed version brakes at 3.12 s. The live version
also allows 3.35 and 3.66 s from GO, chosen from a fresh observation.
The geometry, drive level and clock options change together. This
experiment does not isolate the effect of wheel radius.

## Why the original test gave zero to small wheels

The checker required wheel centres at least 25 mm above the landing
in the final second. The unloaded small-wheel radius is **21.60 mm**.
On the [18 reference stops](mount-reference.json), zero passed that
check and all 18 passed the additional radius-relative checks. The
original stock crossing tests are distinct and passed on all six
small-wheel schedules. The original and later measures agree on
every first-run failure. Scoring changed only after a wheel swap.

The secondary diagnostic uses the installed radius and a separate
strict check within 1.6 mm of it in the last second. Both still
require at least 20 mm absolute centre height throughout, continuous
support, delivered brakes and settlement. The [height analysis](WHEEL_HEIGHT.md)
was recorded after reference inspection. It is secondary. It has no
effect on the original controller or its eligible actions.

| Single retry | Original rescues | Strict radius rescues | New assemblies | Unsuccessful assemblies¹ | Attempts per hold¹ | Cost per hold¹ |
|---|---:|---:|---:|---:|---:|---:|
| Repeat | 12 | 12 | 0 | 44 | 4.57 | 2.97 |
| Direct | 9 | 9 | 0 | 47 | 5.08 | 3.32 |
| Keep wheels and watch | 16 | 16 | 0 | 40 | 4.00 | 2.78 |
| Lower drive | 9 | 9 | 0 | 47 | 4.81 | 3.33 |
| Shift rear drive where possible | 5 | 5 | 28 | 79 | 4.76 | 4.76 |
| Fixed exchange | 0 | 36 | 56 | 76 | 2.46 | 2.46 |
| Always exchange and watch | 0 | 39 | 56 | 73 | 2.33 | 2.43 |
| Conditional exchange | 7 | 39 | 44 | 61 | 2.31 | 2.25 |

¹ Columns use the strict radius diagnostic and all 72 initial trials.
A second assembly costs 0.8 in addition to the [previous cost model](BEAM.md).
It leaves the first assembly unsuccessful even when it rescues the task.
A successful software retry recovers the original assembly. A failed
exchange adds a second unsuccessful assembly.

On the original test, conditional exchange lost nine rescues against
timing alone. The paired change was −16.1 points, with a 95% range
of −26.6 to −6.0. It left 93 unsuccessful assemblies versus 40.
On the stricter radius diagnostic it gained 25 and lost two, a net
41.1 points with a range of 26.8 to 57.4. That still left **21 more
unsuccessful assemblies than timing alone**. Against always exchanging,
the same 39 held after the retry and the conditional rule used 12
fewer exchanges. Twelve conditional exchanges failed versus 17 in
the always-exchange arm. Twenty-eight settings produced failures.
Intervals keep both frames together and resample within drawing.

A review with the outcomes visible found 22 cases in which only a
wheel change in this menu worked. In 12 cases the rule changed wheels
although an unchanged assembly could have succeeded. Those labels are
for evaluation only. The [next study](RISE.md) fixed the new endpoint
and a measurement rule before taking fresh observations.

The stock player blocks powered use of the wheel comparison. The
mechanical model cannot establish actual mounting integrity, clearance
under load or tyre contact. Check [the remaining physical claims](../../docs/transfer.md).
