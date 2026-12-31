# Before spending four wheels, does one ruler reading help?

The [wheel study](MOUNT_PLAN.md) ended. Its original endpoint assumes
a height that a correctly seated small wheel cannot reach. The
[radius-based analysis](WHEEL_HEIGHT.md) suggested a timeout could
justify a smaller wheel. It also showed 12 wheel changes in cases that
at least one software action solved. The largest benefits came from
the three highest ramps.

Reserve a new test before drawing the settings. Fix both the **stopping
criterion and the action rule**. Use only the existing D112 and SF104
drives, with no changes to geometry, part counts, detector, power,
schedule or solver. This checks new drawings and settings on these
two known machines. Earlier results stay separate.

## Interventions

Keep successful starts. On a failed 3.05 s first trial give every
policy one retry opportunity on the paired restart. Four commands
and one measurement decision are enough to compare the alternatives.
No new code calls or simulated screening budget. Retain all invalid
observations and divergences. Use the same image and proposals before
grading any of the fresh retries.

* Repeat the original 3.05 s program.
* Direct video correction uses the same adjacent timer as before.
* Timing watches the original wheels through the retry.
* Exchange watches the retry with the same four small wheels and
  level 7 slots used in the earlier test.
* Timeout chooses Exchange after a timeout and Timing after an observed
  crossing. Stop on an unusable view.
* Measure acts like Timeout on a detected crossing or invalid view.
  On a timeout only, pay for one additional reading of vertical rise.
  If the reading minus 3 mm is at least **200 mm**, choose Exchange.
  If the reading plus 3 mm is below 200 mm, choose Timing. Otherwise
  request a more precise reading and withhold the retry. Charge for
  the reading even then. The extra 0.1 price is an assumption.

The simulator supplies the nominal built rise rounded to the nearest
whole mm with a hidden additive measurement error drawn uniformly
within ±2 mm before rounding. Do not expose the true value to the
selector. This additional input is defined before the vehicle starts.
A conditional request is the only way this input reaches a decision.
The camera itself receives just its calibrated projection. A choice
to change tyres in a simulation cannot authorize the use of a damaged
machine. Ask a builder to inspect a possible joint failure first.

## Fresh assignments and endpoints

Take nominal **17°, 20.9°, 23.7°, 25.3°, 30.5° and 34.5°**. Keep their
discrete stud dimensions even when close to another ramp. Generate
six settings per slope. Use the same `shuffled` function with seed
`wheel-rise-v1/` followed by the angle in tenths. Use the same
16 columns in [the bare camera plan](BEAM_PLAN.md), then one extra
column [−2, 2] mm shared between layouts. Mirror odd indices as before.
Save the 72 starts and possible actions before retry. Cache identical
policy choices within case. Every arm pays for what it uses.

The primary stop must include the same five seconds of wheel-centre
support, minimum 20 mm absolute height, one second of rest with at most
3 mm travel and both brakes in time. For **both** wheel sizes require
all final-second heights to be within 1.6 mm of their installed radius.
This is the previously described tight check, fixed before these tests.
Retain all 501 poses for scoring. Preserve the old absolute endpoint
as a diagnostic. If it disagrees on first successes keep the new
primary cohort, and disclose the disagreement.

Primary contrast is Measure versus Timeout. Count both rescue change
on first failures and change in unsuccessful assemblies across all
starts. Report paired changes and 95% ranges from 4,096 paired
resamples of settings within slope, with both frames retained.
Keep all arms, abstentions, operating costs, wasted exchanges and
camera charges. Score Timing and Exchange separately. Also show the
results of one extra observation priced at zero. An exchange after
a first failure consumes a second assembly, including when successful.
There is no equivalence or noninferiority threshold. Count gained
and lost cases separately. Never infer unobserved physical outcomes.
This is a use of reference simulation and new observations, with
no changes to the engine or model parameters.
