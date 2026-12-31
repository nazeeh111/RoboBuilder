# Test the smallest repair for a missed line

This is a new comparison after examining **first runs** in the unmarked
study. Seventeen D112 starts released a joint in simulation, and the
new camera missed its line in all 17. Two stuck D112 runs also timed
out. The camera cannot identify a loose joint. Treat a timeout as a
reason to inspect the mounting, cabling and grip. On an intact frame,
could exchanging the four large wheels for smaller ones rescue a
failure that braking alone cannot fix?

The question applies to these two-M-motor assemblies. No inference
about all stalls is intended. All 16 earlier [gentler schedules](GENTLE.md)
on the two 104 mm drives failed the stock gate with large wheels.
The original 112 mm [small-wheel programs](qualification.json) and
104 mm [small-wheel programs](wheels.json) did qualify. The nominal
gate and a stop in a particular restart are different tests.

## Reservation

Reserve **D112** and **SF104** on six new ramp drawings, nominal
18.5°, 21.2°, 23.2°, 26.8°, 29.2° and 32.8°. These are new angle and
condition combinations on known related layouts. SF104 has the rear
axle one stud inward. Use six new settings per drawing shared by the
layouts and the eight pairs of bounds in [the bare sensor plan](BEAM_PLAN.md),
with seed `mount-v1/` followed by the angle in tenths. Reflect odd
indices. Use the same 31 stock pieces per layout, large wheels, a
25 mm gap, level 6 and a 3.05 s first brake. Keep even catastrophic
first failures. No rating from one case transfers to a different
layout. No model call, hardware operation or footage of a proposed
physical change is available.

## Menu, deposited before acquisition

Allow one retry after a failed start. The static screen must cover
the parts, all source and target positions, motor events and a
collision-checked insertion sequence. Use the same actual restart per
case. All methods see the same side view and have at most one live
reader, one reassembly and one retry. Cache identical actions and
charge each use. For fixed and live arms, a missed sensor window or
divergence stays in the denominator.

| Method | Action |
|---|---|
| Repeat | Keep the original program |
| Direct | Use the frozen adjacent timer from the unmarked first film |
| Timing | Keep the original wheels. Read the live unmarked trigger using the frozen clock |
| Lower drive | Keep the original wheels. Level 5 from GO. Brake at 3.85 s |
| Shift | On D112 only, move the rear saddle, motor, gears, axle and wheels forward 8 mm to SF104. Keep level and 3.05 s. SF104 has no such move in this menu. |
| Fixed exchange | Use four small wheels, no motor or rail movement. Level 7 from GO and the earliest of the three stock level 7 times, 3.12 s |
| Live exchange | Same exchange, choose among stock level 7 times from the new unmarked retry |
| Conditional | If the first unmarked trigger arrived, choose Timing. On timeout choose Live exchange. On invalid measurement withhold changes. |

The wheel rule changes the diameter of the **whole matched set**. It
retains 27 pieces without disconnecting an axle gear. Permit only
`56145c01` at all four positions. The 9.72 mm decrease is the installed
height change on the floor. Spacing, axles, gears and yaw stay fixed.
The two cameras use the same equations with the corresponding 21.6
or 31.32 mm radius. The live small-wheel menu authorizes only 3.12,
3.35 or 3.66 s from GO and requires at least 125 ms after visual
detection. With no such time, record no action. Never present the
simulation's terminal deadline as a motor suggestion. Measure the
inspection and exchange costs separately from a software change.

## What counts

Primary contrast is Conditional versus Timing on all assigned first
failures. Also compare Conditional with always exchanging, the one-stud
shift, the lower fixed drive and direct feedback. In a separate
audit enumerate which tested changes would have worked in each case
and whether there was a no-rebuild solution. Keep that answer out of
the policy. Neither the ignored first failure mode nor later joint
events may select an action. A simulated separation is not proof of
a physical break. Never advise a restart on a visibly damaged build.

Report final five-second holds and false crossings, missed detections,
restored versus wasted assemblies, attempts and proxy costs per hold.
Count each hardware alteration as a fresh assembly. A new assembly
following a failed original leaves that original unsuccessful. A
software repair that holds removes that chassis from the unsuccessful
count. Use the [prior effort prices](CLOCK.md). A camera costs another
0.1 when used for a live retry. Use 4,096 resamples of paired settings
within angle. Report failed wheel changes even when the rule improves
rescue counts. Claim no benefit from an exchange unless tested on
that very restart.

A separate stock stop audit of the exact six candidate small-wheel
files uses nominal, 1 mm sideways and 50 ms delayed trajectories.
Test after the policy is committed. It is an independent release
check, never a selection input in the trial. Keep the physical guide
dry. A failed release check must accompany any archived comparison
even when the task run held.
