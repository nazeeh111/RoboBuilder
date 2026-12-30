# Can the same camera brake transfer to a different build and ramp?

Simulation only. Lock these cases before any trajectory on either new layout or
course. The earlier 96 mm result is known. The widths, motor type, channel,
nominal 25 mm start gap and 8 Hz sampling are retained. We now test the harder
case where the retry can differ from the first run. No first-film result,
human or simulated, can establish a retry outcome.

## Hardware and approval

Use the new raised E104 (front and rear X at +56 and −48 mm) and T112
(+56 and −56). Both keep the 31-piece pinned drive with 16-stud rails,
two 3710 deck plates and four 32020c01 wheels. Check the part inventory,
geometry, all 31 insertion paths, wiring and discrete clocks. Before custom
runs qualify every branch and both additional fixed timers in stock Ramp 1
with the upstream three-run test. Include every failure. A rejected starting
program makes that frame ineligible. A rejected target cannot earn a win
or be issued as a patch. All resources are shared equally, including the
complete qualification library. Every arm uses a single build. No coder,
controller training or hardware execution is involved.

## Reserve and record

Use the upstream 460 × 304 × 4.8 mm hinged panel generator and the same
352 mm landing with nominal slopes 24, 27, 31 and 34 degrees through
`CrossSim(spec=...)`. Keep the generated seat, actual angle, rise and
horizontal position of the landing. These four custom courses are outside
the earlier stock Ramp 1 qualification and optical comparisons. They
are related to the development ramps, not four new obstacle types.

For each nominal angle A draw 16 paired settings with `shuffled` and
seed `landmark-v1/A`. Share each setting between frames. Columns in order
are first and retry drive multipliers [0.93, 1.13], first and retry extra
delay [0, 0.125] seconds, first and retry lateral offset [−0.0015, 0.0015]
metres, first and retry horizontal origin errors [−1, 1] pixels, first and
retry ruler scale errors [−0.01, 0.01] as fractions. Use the same restart
draw for all arms. The two draws represent unobserved changes between
attempts. They may be larger than real variation. Mirror the camera on
odd setting indices on both attempts. Use neutral simulated surfaces and
the existing RGB renderer, including a red marker midway between the
two facing hub origins. Do not use part poses to estimate marker motion.

## Arms

All start at drive level 6 and a 3.05 s brake. Lock each first observed
prefix, decision and hold result before making any retries. Stop on a
successful hold. Allow at most one retry after failure.

1. **Unchanged** repeats the original 3.05 s timer.
2. **First film** uses the time computed from that first film only.
   If the marker failed to reach the line by 3.875 s, add 300 ms to the
   first timer. An invalid observation gives no proposal.
3. **Live** uses exactly the same rule for the trigger but on the
   current retry. A missed trigger ends the program at the deadline and
   receives no credit. Missing or ambiguous measurements stop with no credit.

Give every arm the same camera opportunity and record its prefix. Only
the third arm acts on a retry observation. The controller receives just the
axle span, crest distance, calibration and consecutive RGB samples from GO.
Compute the line from the horizontal distance to the landing plus half the
axle spacing plus 16 mm, rounded to the nearest 5 mm. This maps the old
96 mm design on stock Ramp 1 to 470 mm. Keep the earlier 125 ms processing
allowance, round up to a 50 ms slot, clamp between 2.85 and 4.05 s, and
apply the same jump guard. Check the actual motor program and clock
against the qualified file. Never read a post-decision frame for control.

## Analysis

Keep [the full-model crossing and hold tests](HOLD_PLAN.md), with 501 samples
at 100 Hz. Simulate ten seconds and count divergences, missed triggers,
incomplete windows and missing brakes as failures. A crossing by itself
is insufficient. For every arm report rescues among first failures,
overall successful holds, crossings without holds, failed builds,
attempts per success and the same cost proxy. Primary contrast is live
minus first film among all failed starts. Also show unchanged and each
slope and frame. Bootstrap 4,096 times by setting within angle, keeping
both frames in a block and recomputing the ratio. These intervals condition
on the four courses. Report paired gains and losses. All camera and
compute costs outside the proxy must be identified. Publish inputs and
outputs separately, including the null physical result.
