# After an observed failure, what crossed?

Of seven original robots with a directly comparable replacement, **zero
crossed on the next try and six replacements crossed on try zero**.
This result describes the original authors’ hardware loop. The authors
selected failed builds and could observe multiple failures before making
changes. A comparison with a second take of the original is therefore
subject to selection bias. It cannot tell us which branch to take after
a single failure on a new course.

The [analysis plan](../REDESIGN_PLAN.md) was fixed after the first audit
had examined the trial labels. These are exploratory results. The
original four-obstacle holdout and the predictor remain unchanged.

## Two tests per branch

Each branch pays for the initial failure. One uses try 1 of the original.
The other uses try 0 of the authors' changed hardware and commands.
The last column is the frozen controller's advice given only the
original's try 0 motion. We never credit it with designing the replacement.

| Course | Source | Original try 1 | Redesign try 0 | Recorded redesign tries, in order | Advice |
|---|---|---|---|---|---|
| Bridge 1 | Astra | Failed | Crossed | 0–2 crossed, 3 unscored | Revise |
| Bridge 2 | Astra | Failed | Crossed | 0–2 crossed | Revise |
| Bridge 2 | Sonnet | Failed | Crossed | 0–2 crossed | Revise |
| Bumps 2 | Opus | Failed | Crossed | 0–2 crossed | Revise |
| Seesaw 1 | Sonnet | Failed | Crossed | 0 crossed | Revise |
| Steps 1 | Sol | Failed | Crossed | 0, 2 and 3 crossed | Measure |
| Steps 1 | Opus | Failed | Failed | 0–2 failed, 3 unscored | Measure |
| Steps 2 | Sol | Failed | Unknown | 2–4 crossed | Revise |
| Steps 2 | Opus | Failed | Unknown | No recording | Revise |

A later crossing cannot substitute for a missing first take. Two robots
on Steps 1 had a low-motion cue. One replacement passed and the other
failed on its first attempt. We have no measured response to the
requested extra diagnostic on either robot.

| Paired subset | Retry | Change design |
|---|---:|---:|
| Successful tasks | 0 / 7 | 6 / 7 |
| False simulated passes, including the first failures | 14 / 14 | 8 / 14 |
| Distinct unsuccessful geometries | 7 | 8 |
| Tests per success | Undefined | 2.33 |
| Total cost units | 16.695 | 20.120 |
| Cost units per success | Undefined | 3.353 |

A trial costs one unit. Add pieces divided by 200 and 0.5 for a printed
design on first use. We count one assembly per distinct design in each
case and assume reuse between takes. Neither the actual bill nor the
number of physically discarded assemblies is known. The replacement
branch achieved more successes and left **one more** unsuccessful
geometry.

The paired success difference was +85.7 percentage points with a
descriptive 95% obstacle-resampling interval of +57.1 to +100. The
change in unsuccessful geometries per assigned task was +.143
[0, +.429], and in cost +.489 [+.310, +.917]. These intervals use all
256 ordered resamples of just four obstacles. Under every completion
of the two missing first outcomes, 6–8 of the 9 replacements would
have crossed and none of the original robots crossed on try 1. These
are missing-data bounds, independent of the resampling calculation.

## Could a simulator adjustment have predicted the replacements?

Predict each exact replacement using its published simulated pass,
size, mass, components, program features and, where allowed, the
original's filmed failure. The target's clips and outcomes are excluded
from the prediction interface. [Regression tests](../../checks/test_redesign.py)
substitute unusable labels for all targets and second attempts, and
require predictions to stay the same.

| Probability forecast | First attempt, 7 known | Any recorded success, 7 known |
|---|---:|---:|
| Every simulation pass transfers | .1429 | .0000 |
| Development frequency | .1292 | .0506 |
| Frozen pre-build predictor | .1294 | .0523 |
| Update only on a correction decision | .1294 | .0523 |
| Force the shared-error update | .1211 | .0310 |

Entries are mean squared probability errors. Lower is better. The two
columns contain **different groups**. The second includes Sol Steps 2
and excludes Opus Steps 1, whose last record is unscored. All seven
known outcomes there are successes. Its zero nominal error is therefore
uninformative about discrimination.

The rule selected seven revisions, two measurements and no corrections.
Forcing a correction after every failure reduced the first-take error
by .0083 on observed cases, paired 95% interval −.0242 to +.0145.
Across all nine cases, assigning the same missing outcomes under both
methods bounds the error difference between −.0131 and +.0147. We keep
the original judge and policy unchanged.

## Evidence and replay

All nine parents have identical design bytes across the two releases,
and none of the paired clips has an exact earlier recording hash.
The authors' detailed simulator fitting ledger is unavailable. All
replacements differ from the parent in geometry, hardware and commands.
The historical simulation pass comes from the pinned final-design table.
We have not re-qualified these nine under today's rules.

The [source verification](https://github.com/nazeeh111/RoboBuilder/actions/runs/52350682703)
fetched the nine exact redesign JSON files and decoded 33 additional
recordings totalling 2,600,726,991 bytes. Nine were try 1 controls
and 24 were available redesign recordings. Original take 0 is reused
only as the initial observation. The recording's author verdict,
including any missing verdict, determines the endpoint. The motion
extractor supplies no new crossing labels.

Run `python checks/redesign.py` offline. Open the evidence viewer and
select a row under **Retry the same robot or change it?** to inspect
the matching recordings. See the [clean checkout instructions](../../docs/reproduce.md#follow-up-recordings).

[Design counts and motion measurements](measurements.json) ·
[Cases, forecasts and bounds](report.json) ·
[Trial source and CC BY attribution](../trials/CREDIT.md)
