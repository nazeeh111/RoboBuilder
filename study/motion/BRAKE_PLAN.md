# Can one visible event resolve conflicting stop times?

The timing patches have crossed in the two older reduced simulations.
The separate original multibody check has revealed poor stopping on
the stock landing, 1/5 for 3.50 seconds and 0/5 for 3.85 seconds.
The previous frame and timing policies must stay frozen.

## Another information budget

Evaluate an additional **simulation-only** controller for the exact
96 mm d2 robot, in its own study. It can see a fixed camera on the next
run. It cannot see any future frames or trial status. This is an
extra measurement compared with the original experiment. No command
is sent to hardware. Count trials with no usable decision as failures.
The controller is a marker crossing rule, not a diagnosis of the
unobserved physical mechanism.

Use the centre of the rectangle formed by the wheel hubs, projected into
a perpendicular camera. This requires a different marker from the earlier
centre-of-mass camera. It is defined in both rigs. Continue level 6 from
GO. On the first 8 Hz sample at or beyond 470 mm, allow 125 ms processing
and round the brake time up to the next 50 ms, bounded at 2.85 and 4.05 s.
For a 96 mm axle span the hub midpoint threshold corresponds to a rear
axle at 422 mm on the flat, 16 mm into the landing. The fixed upper time
fires if no crossing is observed by 3.875 s. An invalid position or a
jump greater than 100 mm stops the experiment with no credit. The
real-time hardware latency, camera reliability and coverage remain unknown.

Encode each individual marker frame losslessly without a future frame.
Extract red-marker centroids with the same tracker. Give only consecutive
horizontal samples to the latch until the decision. Keep the chosen
prefix and its digest. For offline branching, take that prefix from a
simulation which does not brake before 4.05 seconds, commit the
resulting branch choices, then rerun each compiled program from GO.
Verify every measured prefix of the actual branch, including the last
decision pixel. A disagreement or a branch that fails any of the
unmodified reference checks cannot receive credit. Never select based
on the final state. Replaying a deterministic prefix is an engineering
check. This does not establish live response or a hardware latency bound.

## Locked cases

Compare braking at 3.05, 3.35, 3.50 and 3.85 seconds and the event rule.
All programs keep the original levels, gap, hardware and wiring.
Run all four fixed programs regardless of case. Every comparator has
access to the same prefix. Recheck the two named examples and five full
[reference settings](HOLD_PLAN.md) as retrospective diagnostics.

Before measuring a new trajectory, reserve 12 independent fresh full
multibody settings. With `Random("brake-full/1")` draw shuffled column
strata as in PLAN.md, over drive factor [0.94,1.12], delay [0,0.110] s
and lateral offset [−0.0015,0.0015] m. Preserve all five-second hold
criteria and the 100 Hz measurement of that audit. No short-deck claim
on this cohort. Separately reserve 48 synthetic reduced short boards with
`Random("brake-spatial/1")` and the same ranges as the previous 12 short
boards expanded to 48 strata. Do not apply the earlier post-draw jitter.
Use two further shuffled columns for drag [0.018,0.061] and longitudinal
shift [−0.005,0.005] m. Use fixed, new names beginning with `holdout` to
initialize the original placement randomizer. Score at 0.5 ms with
a 0.25 ms check for the first 12 settings and the two examples.

Report every program, every missed trigger and rejection, paired wins and
losses, and 4,096 paired whole-setting bootstrap samples in each new
cohort. Use the original d2 and +300 ms as primary controls. Keep the two
cohorts separate. No extra build is allowed. Replay of a prefix and
qualification checks are additional simulator computation. A possible
improvement would concern the extra camera, not the frozen one-clip arm.
