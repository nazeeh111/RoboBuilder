# What happens on try zero?

**The first recorded attempt succeeded on 17 of 29 held-out robots.**
Twenty crossed at least once and 17 succeeded on all three recorded
attempts. Three of the 20 gallery successes had a failed first try. Across
the 87 labelled attempts, 55 crossed. The 87 attempts come from 29 designs,
not 87 independent machines.

This is a secondary audit of the [authors' licensed release](CREDIT.md).
The [analysis plan](../TRIAL_PLAN.md) was written after the gallery study
and before reading these trial labels. The [video comparison](../TRIAL_VIDEO.md)
was specified after looking at the labels and before extracting raw motion.
The final common-first analysis is exploratory. The predictor and the
original study are unchanged.

## Linking attempts to physical designs

The pinned tables contain 296 final-design records and 417 physical rows.
416 rows name a file. The immutable file tree contains 395 different video
digests across those paths. The benchmark accounts for 191 rows. Hardware
redesigns account for 42, the early collection for 115 and the all-in-one
task for 69. Gallery files use different encodings. We never pool the
two sources as independent recordings.

Each eligible attempt must point to a unique published design with the
same agent, course, level, cohort and paired simulation ID. The Cross or
Cross+Print submission must match at the recorded time, part count, mass,
print count and full physical program. We compare parsed JSON after deleting
only the name and description, with the motor events also checked separately.
A stricter view requires identical file bytes. The join accepts 67 designs
and 188 benchmark recordings. Of those designs, 61 have byte-identical
files. The six others differ in metadata. Three recordings of a Light entry
do not supply an eligible simulation pair. The full original gallery study
covers a different set. Across shared identities there is no disagreement
between the gallery label and any recorded crossing.

Use only the attempt with the explicit index 0 for a first-try estimate.
Some series have gaps, so the least available index is not always zero.
Missing, unknown and missing-at-random are different conditions. We make
no random-missingness assumption. On the four reserved obstacles, 29 of
40 official passes have a traceable trial 0 and three labelled recordings.
All 11 missing submissions are level 3. If none or all of the missing first
tries succeeded, the rate across all 40 would fall between 42.5% and 70%.

| Held-out obstacle | Designs | Passed on try 0 | At least once | All attempts | Attempts crossed |
|---|---:|---:|---:|---:|---:|
| Bridge | 8 | 4 | 5 | 4 | 14 / 24 |
| Bumps | 6 | 4 | 5 | 4 | 13 / 18 |
| Seesaw | 8 | 7 | 7 | 7 | 21 / 24 |
| Steps | 7 | 2 | 3 | 2 | 7 / 21 |
| Total | 29 | 17 | 20 | 17 | 55 / 87 |

The 58.6% try-zero success rate has a paired obstacle-resampled 95% interval
of 37.0% to 78.6%. All 29 were simulated passes, so the first-try false-pass
share is 41.4%. Any recorded success raised the apparent crossing rate by
10.3 percentage points, with a descriptive 95% interval from 3.2 to 15.4
points. These are the 256 ordered resamples of four whole obstacle groups.
Few clusters and a curated selection limit generalization.

## Prior exposure

The [paper, section 3 and Appendix G](https://arxiv.org/html/2611.23855v1)
says benchmark designs were excluded from fitting. The dataset card calls
`round1` the first builds. We found **21 exact video hashes** in both
`benchmark` and `round1`. They cover all four level-one ramps, Sonnet's
level-one bridge and both GPT agents' level-one seesaws. Each accounts for
three attempts. The last three designs supply nine reserved recordings.

The early rows do not name their calibration design or simulation. A second
copy of a file may reflect dataset organization alone. The release does not
identify the precise subset used for parameter fitting. This evidence neither
establishes that those clips trained the simulator nor certifies complete
independence of the rest. We retain the frozen primary analysis and show
results with all such builds removed.

| Inclusion | Passed on try 0 | Any pass | Upstream Brier | Constant | Fitted |
|---|---:|---:|---:|---:|---:|
| Matched | 17 / 29 | 20 / 29 | .414 | .278 | .289 |
| Remove early overlap | 15 / 26 | 17 / 26 | .423 | .283 | .294 |
| Identical design bytes | 14 / 26 | 17 / 26 | .462 | .304 | .316 |
| Both restrictions | 12 / 23 | 14 / 23 | .478 | .314 | .325 |

Brier means squared error of the predicted success probability. On all 29
cases the fitted adjustment changed this loss by −.125 versus always
predicting a pass, interval −.216 to −.044, and **+.011** versus the
development constant, interval +.001 to +.020. The constant remained
stronger than the fitted prediction under every filter. The model was fitted
for a build-level crossing outcome. Scoring a first try tests a different
endpoint and provides no reason to promote the adjustment.

## Replay the policies on raw video

For each build, join the raw physical try 0 to the simulation of its exact
submission. Never borrow the selected gallery clip for the action. We decoded
all 29 first trials plus the six rope recordings. The 35 original files total
1,389,794,017 bytes. Their verified motion summaries are in [takes.json](takes.json).
The policies see the cue only after committing a design. No video frames are
distributed. The historical comparison uses mixed authors, two slots, the
same items and prices, and five shared shuffles per task. Common fabrication
rules exclude Opus Steps L2 from the first-try menu.

| Policy | Solved | Fails / tries | Tries / success | Cost / success |
|---|---:|---:|---:|---:|
| Original order | 37 / 40 | 20 / 57 | 1.54 | 2.16 |
| Direct video feedback | 35 / 40 | 22 / 57 | 1.63 | 2.28 |
| Fitted ordering and feedback | 40 / 40 | 15 / 55 | 1.38 | 1.82 |

These are 40 replays of eight historical tasks. Fitted minus direct success
was +12.5 percentage points with paired 95% interval 0 to +25. The failed
attempt difference per task was −.175, interval −.400 to +.025. With both
identity restrictions, the counts solved fall to 28, 27 and 30 respectively.
The gallery endpoints on the exact same menus are in [report.json](report.json).

## Does the video update help after an identical start?

We then enumerated every candidate order and averaged within tasks first.
For the first four rows each policy starts from the same first candidate.
Only a failed start reveals its motion. The last two rows allow the fitted
model to choose the first candidate. The code cross-checks the corresponding
actions and outcomes against every original seeded slate.

| First choice | Second choice | Gallery | Try 0 | Try 0, strict |
|---|---|---:|---:|---:|
| Common | Next in order | 85.0% | 89.6% | 66.7% |
| Common | Direct feedback | 85.0% | 93.8% | 71.9% |
| Common | Pre-build score only | 85.0% | 96.9% | 75.0% |
| Common | Fitted feedback | 82.5% | 90.6% | 68.8% |
| Ranked | Pre-build score only | 80.0% | 100% | 75.0% |
| Ranked | Fitted feedback | 90.0% | 100% | 75.0% |

On try 0, the common-start fitted policy solved **3.125 percentage points
fewer** tasks than direct feedback, paired 95% interval −9.375 to 0 points.
Its failed attempts per task fell from .469 to .438, but at the cost of that
lower success rate. Of 11 distinct failed starts with another option, three
changed the second decision versus direct feedback. On Bridge L1 after
Astra both choices crossed. On Steps L1 after Opus and after Sol the policy
requested an unavailable measurement. Direct feedback rescued the Opus
case. The pre-build score alone selected a passing option for both. This is
why reporting saved experiments alone is misleading.

The same-actor free design counterfactual remains unobserved. The analysis
can identify which filmed robot would have been chosen within a fixed set,
not whether a new redesign would have worked.

## Redesigns on reserved courses

[Compare nine original and replacement programs](../redesign/README.md) after the original robot failed. The analysis uses the replacement’s own recorded trial numbers and separately tests the frozen shared-error adjustment.

## Rope retest

The Sonnet original, simulation `sonnet-5.5/cross/rope_L1/019`, failed
tries 0, 1 and 2. The [redesign](../../examples/rope-retest.json), explicitly
linked to that parent, crossed three times. It changed the hardware and
commands. It has two chains and 176 pieces, versus three chains and 180
pieces originally. The redesign's reported simulation took 5.149 s. The
fresh unmodified current-rule check gave 5.099 s, 4.679 s at a 1 mm offset,
and 5.099 s with the command delay. The difference from the published time
is retained. No delivery or stopping claim follows from a crossing.

Across 19 released redesigns, 15 have retest recordings. Thirteen show at
least one pass. Two have failures and an unlabelled take. Four have no
recording. Outcomes for unlabelled or absent attempts stay unknown. These
are the authors' historical results, never labels for the extension's proposals.

## Reproduction

Run `python -m forge attempts`, then `python checks/matched.py`. Both are
offline. The [table join](../../checks/acquire_trials.py), [raw videos](../../checks/native_video.py),
[paired ledger](report.json) and [matched starts](matched.json) are independently
replayable. See [the clean-checkout guide](../../docs/reproduce.md) for full
downloads and [the credit note](CREDIT.md) for licensing.

[Table revision](source.json) · [Table reconstruction](https://github.com/nazeeh111/RoboBuilder/actions/runs/52273825862) · [Complete 35-video and simulator rerun](https://github.com/nazeeh111/RoboBuilder/actions/runs/52273812358) · [Exact retest program](https://github.com/nazeeh111/RoboBuilder/actions/runs/52275798081)
