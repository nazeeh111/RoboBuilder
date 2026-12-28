# Final transfer test on shorter landing platforms

This final virtual experiment follows the first coding study, the Linux
conditional-retry study and its separate spatial stress check. In both
engines, knowing a measurement frequently changed the choice but also
triggered replacement chassis in worlds where no program could succeed.
The next hypothesis is that an observation should prompt rebuilding
only when a second, independent dynamics formulation also predicts
enough improvement to pay for it. This is a simulated policy study.

## Freeze and isolation

Reserve the whole short-deck interval **50 to 85 mm removed** from the
352 mm standard landing. No deck this short was in any of the training
banks. Twelve stratified cells use seed 800173 and independent orderings
of grip 0.60–1.04, power 0.76–1.14, delay 0–120 ms, lip displacement
−1 to 4 mm and landing reduction 50–85 mm. Five repeats per cell use the
same five order seeds. Jitter power and grip by ±0.015, vary drag,
start position, lateral offset and initial yaw using the fixed streams in
[short_deck.py](../checks/short_deck.py). The hidden test uses the 3D
model at 0.5 ms with the earlier half-step spot check at 0.25 ms.
Retain every setting, regardless of feasibility.

The official judge is still the unchanged nominal approval gate. A change
to the hidden landing tests structural uncertainty. It does not certify an
official change to a course. Keep the footage, simulation and coding records
for these cells out of fitting. The previous twelve virtual cells are now
explicitly development data for this follow-up. Their earlier results stand.
There is no reuse of reserved physical labels for training.

## Method before new evaluations

Use only the earlier planar bank and the 1 ms spatial bank, with 60
scenarios and 12 programs apiece, as training. Give each model the failed
program ID, observed failure category and 8 Hz arrival frame. Condition
on failed simulated settings for that program. Estimate similarity with
an exponential timing kernel and a mismatch multiplier on failure type.
Fit the timing scale from 1, 2, 4 or 8 frames and the multiplier from
0.1, 0.4 or 1 independently per engine. Minimize squared error of success
forecasts for all other programs, leaving out a whole operating cell
each time. Give each cell with observed failures equal weight. Break ties
in favor of the broader kernel. Do not tune on the new results.

Compare remaining options by their smaller estimated probability across
the two engines. Give a success five utility units. Charge 0.2 per attempt,
0.8 per new chassis and 0.1 per reading. A new option must have positive
net value. Keep choices within 0.25 of the optimum, as in the original
conditional study. A reading of speed or grip has the same three bins and
assumed 90% reliability. For each possible signal compute a common
continuation decision using both models. Request the single most valuable
reading only if the smaller of the two expected net benefits is positive.
Keep a no-measurement ablation. The model is allowed to stop. Explicitly
report when the compiler gives the coder a singleton.

Use the earlier four-call Qwen3 budget, exact program grammar, measured
camera inputs, initial proposal and historical cost limits in every arm.
Compare the upstream judge control, direct camera feedback, active policy,
previous conditional retry with and without a reading, and this agreement
test with and without a reading. Reuse Linux calls only on exact prompt,
runtime, seed and grammar matches. Report hit rate and wasted chassis
per assigned task as co-primary outcomes. Compare against direct feedback
and conditional retry without a reading. Also report ordinary false passes,
cost, skipped feasible cases, token usage and paired intervals over whole
operating cells. No post-hoc change to the rule or reporting subset.

A gain in the new 3D simulation would justify further physical tests.
It cannot establish success, safe stopping, cost savings or superiority
on the real obstacle course.
