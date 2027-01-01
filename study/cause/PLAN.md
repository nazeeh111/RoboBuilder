# Which change could explain the rope result?

## Scope before acquiring new trajectories

The original and redesigned Sonnet Rope 1 builds have known outcomes.
The original failed three times and the redesign crossed three times.
The authors changed both mechanism and control. The published simulation
camera follows the robot. The physical film uses a different fixed view.
The [original replay](../EVIDENCE.md) and [recording audit](../trials/README.md)
are public. None of the known labels counts as a newly blinded test.

The question is whether a simulator adjustment that explains the
original failure also predicts the separate redesign and other builds.
A second question is whether the mechanism and motor edits can be
distinguished by these observations. The answer may be that neither
claim is warranted. This is a retrospective falsification exercise.

## Record before choosing

* Use only the exact original and redesign without any unsupplied
  geometry. Preserve their source digests. Run four virtual combinations
  by exchanging just the complete `motor_program`. Both control `m_f`.
  Use the original rule context for the original body and current rules
  for the redesigned body. The two hybrids are unbuilt. They will
  receive no physical scores, power interface or build recommendation.
  The three-chain original remains outside the current limit.
* Use the published MuJoCo engine and nominal, plus 1 mm lateral and
  50 ms post-start command-delay checks for each combination. Record
  complete trajectory verdicts, motor receipts and sampled horizontal
  drum centres at 12 Hz for the first seven seconds, or until simulation
  ends. Compare nominal model times to the already deposited judgments.
  Record engine divergence and missing results explicitly.
* Test seven sets of assumptions. The released parameters come first.
  The six probes in preference order are the upstream supply scaling
  at 0.80, twice the axle friction torque (`axle_fric_nm`), cord tension at
  0.60 of its default, the same supply scaling at 0.60, four times
  the axle friction torque and finally 0.80 supply with twice the
  axle friction torque. Preserve the other parameters. The supply
  probe follows `robobuilder/sim/run.py`. These are sensitivity tests,
  with no claim to measured parameter values. The full grid costs
  84 additional simulation runs. No engine file changes.

## Compare travel across cameras

Do not subtract image coordinates of the moving simulation camera
from the fixed field camera. Compare maximum horizontal displacement
of the midpoint of the drum pair from its starting position in units
of the initial separation. Use simulated world coordinates and a
separate fixed-view proxy on the original gallery clip at 12 Hz.
Use the existing two clicks from `unmarked.DEV`. Measure the first
seven seconds, at most 84 image samples. Use the first 84 post-GO samples for the solver displacement too. Require both previously frozen
readers to supply every sampled pair and agree to within four pixels
per point. Show gaps and request a check if they disagree. Calculate
a conservative range over both traces with a two-pixel coordinate
allowance at the starting and later positions. Treat an upper bound
of at most half a starting separation as very little visible travel.
No claim of exact projection, known physical GO, metric ground truth
or a guarantee between samples. The gallery is separate from the
numbered trials.

## Nomination and held-out hardware

The selection function receives only the original failed observation
and the three original-body, original-program rows per hypothesis.
First prefer hypotheses that fail all three simulated crossings
without solver failures and keep drum displacement below or at half
a spacing in every view. Break ties in the fixed order above. If none
qualifies, take the fewest predicted crossings and then smallest worst
travel as a stress probe only. An inconclusive observation also limits
the result to a probe. Do not select a missing or diverged prediction.
Freeze this nomination before simulating other reserved hardware.
Report all original fits, including tied or conflicting explanations.
For each probe matching the original, tabulate changes on exchanging
only the program, only the mechanism or both. Requiring all three
conditions to cross is a descriptive robustness summary.

Score the nominated probe and released model on the separate exact
redesign, then compare the two models on each available
unprinted design from the **existing** four reserved obstacle groups
using that design's own historical rules. For this second comparison
the two engines receive the same original file, never a substituted
motor program. Restrict to a traceable numbered try zero, byte-identical
design and no known overlap with the early collection. The current
archive gives 23 such designs. Use one plain trajectory per model and
design. Record coverage, false passes, missed real crossings and
paired accuracy across every comparable design with a descriptive
95% interval from all ordered resamples of four whole obstacles. Show
missing cases. Do not substitute selected gallery labels or count
three trials as three independent builds.

This uses different physical hardware from the fit case. Existing
outcomes were seen in prior evaluations and prior exposure of the
upstream simulator cannot be ruled out. Only consider further testing
of a correction if it matches the original, retains every observed
redesign crossing, improves on the separate obstacle comparison,
creates no new missed successes and has no missing comparison.
Nothing here installs an adjustment. Failure of the test is a reason
to collect mechanism-specific evidence before spending a new build.
