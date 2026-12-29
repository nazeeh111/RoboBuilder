# What changed when the simulation was wrong?

**No reduction in real fabrication waste has been demonstrated.** The physical data are historical. Previously built robots can be reordered in a replay. We cannot observe the physical outcome of a different program or assembly without testing it.

The evidence suggests four priorities for the next build.

* Count each take. In the reserved [trial tables](trials/README.md), 17 of 29 designs crossed on the initial attempt and 20 crossed at least once. Nine files from three of these designs also occur among the early builds.
* A global grip reduction turned a real steps success into a predicted failure. It did not fix the bridge error. Keep the original physics.
* The first matched coding-model trial saved seven failed attempts yet wasted **14 more chassis**. Count chassis, not only attempts.
* A new measurement changed six decisions in the 80-case controller study. The controller without the measurement solved exactly as many tasks at slightly lower cost.

## Crossing and braking

The [unmodified Cross tool](harness/README.md) accepted the original
Ridge 96 and its retimed version. Both reached the goal at 2.09 s in a
high-supply, late-command challenge. Continuing the motion after credit
revealed a front wheel-centre exit at 2.92 s for the original, before
its brake at 3.165 s. In the separate 48-trajectory screen, 14 accepted
crossings missed the five-second support and rest check. The revised
program with a 2.49 s brake passed four of four screening cases and four
of four further checks. It had 33 of 64 C++ passes versus 37 for the
original. We prioritize the additional stopping evidence for the
recommended first kit. This decision remains specific to the modeled
conditions. Even the revised tyres may overhang a real board.

A [separate displacement test](harness/README.md#can-a-short-roll-predict-when-to-brake)
used a stricter tyre-clearance endpoint. In 16 new simulator settings
with five repeated sensor draws each, conditional measurement produced
80 of 80 strict stops, matching always measuring with 40 fewer readings.
The fixed 2.49 s program achieved 75. All five differences came from one
setting. The paired 95% interval for added success was 0 to 18.75 points.
The conditional choice cost 84 units and used 120 tests, compared with
80 units and 80 tests for the fixed brake. A noisier sensor at 6 mm
standard deviation caused a missed stop. Physical savings remain unknown.

## The same robot or the authors’ replacement?

[Follow the nine hardware changes](redesign/README.md) on the reserved courses. The authors changed both hardware and control. In seven cases with paired recordings, six replacements crossed on try zero. Zero original robots crossed on try one. Two first-take outcomes for the redesigns are unavailable. Even in the seven cases with known results, more crossings went along with one additional unsuccessful design geometry and 3.425 additional cost units. The authors may have observed repeated failures before selecting these cases. This comparison of recordings provides no causal estimate for a new controller.

The unchanged decision rule recommended revision seven times and asked for a measurement twice. It never selected a simulator correction here. Forcing the shared-error adjustment on all seven observed first takes lowered the squared probability error by .0083. The paired interval spans zero, and the two missing takes can reverse the result. No change was adopted.

## Tests on new landing lengths

After the earlier comparisons, we reserved platform lengths outside either simulation training bank. On 60 new 3D scenarios the [two-model controller](agreement/README.md) solved 17 tasks and spent 80 attempts, versus 17 solves and 106 attempts with conditional retry without sensing. Both wasted 43 chassis. Direct feedback solved 14 and wasted 46. Active feedback solved 18 and wasted 54. The new policy stopped on 30 failures. Four of these were recoverable in the complete simulation bank. It did not buy an extra measurement or replace hardware. Its improvement over the simpler rule was fewer tests. There is no evidence in this comparison for superior measurement or rebuild decisions on real robots.

The [hindsight check](agreement/README.md#what-could-a-perfect-decision-have-saved) puts a limit on the opportunity for redesign. Of 50 initial failures on the shorter landings, 39 had no successful program in the approved library. Eight were recoverable on the same chassis and three required a new one. The active controller made 12 replacements, ten of them in settings where no approved program worked.

[CPU sensitivity](linux/README.md) · [Cross-solver and time-step disagreement](spatial/README.md) · [Physical trials required](../docs/transfer.md)

## Can the published passes be reproduced?

On the [original ten-course self-test](reference/README.md), two historical acceptances failed again on independent fresh runs. The Bumps robot lost a stud joint in the plain run despite three physical crossings. Wall failed the offset test and had three physical failures. The published and fresh verdicts both made two errors over the nine robots with numbered try-zero labels. This is a check of ten references. Most published acceptances were not re-run.

Removing both from the selection pool and recomputing changed prompts left the Qwen3 success counts unchanged. Every policy incurred one more failed attempt. With the Bumps pass removed, the historical gallery false-pass rate is 12 / 34 and the individual first-try rate is 12 / 28. These are sensitivity checks. The original estimates below use the frozen historical population.

## Historical prediction

The four reserved obstacle families never entered the fit. An observed success means the project gallery marks that submitted robot as having crossed. The gallery is a curated build-level record. It is not a random sample of individual attempts. [Acquisition, exclusions and upstream exposure](EVIDENCE.md)

| Held-out obstacle | Matched passes in simulation | Crossed in the field | False passes | Missing |
|---|---:|---:|---:|---:|
| Bridge | 12 | 7 | 5 | 0 |
| Bumps | 8 | 6 | 2 | 1 |
| Seesaw | 8 | 7 | 1 | 1 |
| Steps | 7 | 3 | 4 | 3 |
| **Total** | **35** | **23** | **12** | **5** |

Among the 35 matches, 65.7% crossed and 34.3% were false passes. Resampling whole obstacle families gives a descriptive 95% interval of 18.8%–48.3% for the false-pass share. There are just four clusters. If all five missing labels were failures, 23 of 40 accepted builds would have crossed. If all were successes, 28 of 40 would have crossed. That range is **57.5%–70.0%**. We cannot estimate performance on designs rejected in simulation.

The probability correction is a regularized logistic model of real success given a simulated pass. Inputs include size, mass, level, simulated time, component counts and program complexity. Development-only cross-validation holds out one obstacle at a time. It selected strong shrinkage. The pre-build estimate never reads the physical outcome or the clip. A Brier score is the mean squared difference between a predicted probability and a zero-or-one outcome. Lower is better.

| Forecast | Brier score | False passes at a 0.50 threshold |
|---|---:|---:|
| Every official pass will cross | 0.3429 | 12 / 35 |
| Smoothed development frequency, 0.775 | **0.2392** | 12 / 35 |
| Fitted correction | 0.2423 | 12 / 35 |

Corrected minus constant was +0.0031 with a paired cluster interval from −0.0070 to +0.0121. The fit improved on certainty, but yielded no evidence of a better forecast than the constant. The threshold rejected nothing. The case for better ranking must be tested separately. [Predictions and intervals](comparison.json)

## Direct intervention on the simulator

We ran the unchanged MuJoCo implementation with two parameter files. The contrast reduced four grip coefficients by 20%. There were no edits to geometry, code or controller timing. Each data point is a plain trajectory, not a new build authorization.

| Group | Cases | Nominal errors | Lower-grip errors | Result |
|---|---:|---:|---:|---|
| Development | 4 | 2 | 3 | Missed Sonnet ramp L1 and left both original failures unresolved |
| Independent reserved obstacles | 4 | 1 | 2 | Missed Sonnet steps L1 and retained the bridge false pass |

The contrast failed the predeclared nomination rule. The four reserved checks were run regardless, as specified. Neither group establishes the cause of a particular failure. See [plan](CONTACT.md), [development run](probe-development.json), [reserved run](probe-reserved.json) and [paired identities](audit.json).

## Does an error predict a failure on a different build?

The [cross-build check](trials/crossbuild.json) uses first recordings, then evaluates the frozen shared-error correction on different hardware under the same task and rules. Eleven failed starts supplied 29 directed pairs involving 20 distinct targets on seven tasks. Each task gets equal weight, then each failed start, then each alternative. Frames and repeated targets are not treated as independent builds.

The policy chose revision nine times and requested a measurement twice. It chose no simulator correction. Forcing the adjustment on every observation changed the mean squared forecast error by −0.0010, with an obstacle interval from −0.0182 to +0.0120. On identical files with no early overlap the change was +0.0019, interval −0.0156 to +0.0249. These exploratory contrasts do not support promotion or prove that the policy would detect a genuine simulator fault.

## Historical ordering

Each episode starts with the same eligible menu in all arms. The control consumes the common shuffled order, with the unmodified upstream pass as its gate. Direct feedback uses a measured motion cue after a paid try. The fitted policy orders by pre-build probability and uses a shared-failure model after a miss. A requested measurement without evidence consumes the remaining slot. No alternative receives another robot's outcome. The menu study combines recorded submissions from different coding agents. It isolates the decision layer, not the model author.

Within each obstacle and level we kept the largest group with the same recorded fabrication and print rules. Different rules removed two cases from the menu. Ten tasks remain. Each was replayed in five orders with two slots and a stop on success. In this table each selected archived design is one experiment. Cost is 1 plus the piece count divided by 200 and 0.5 for a print, with 0.2 for a measurement.

| Policy | Solved | Failed tries / all tries | Tries / success | Total cost | Cost / success |
|---|---:|---:|---:|---:|---:|
| Upstream order | 40 / 50 | 30 / 70 | 1.75 | 104.71 | 2.62 |
| Direct video cue | 39 / 50 | 31 / 70 | 1.79 | 104.10 | 2.67 |
| Fitted ordering | 45 / 50 | 20 / 65 | 1.44 | 91.70 | 2.04 |

The success difference versus direct feedback was 12 percentage points, with a 95% paired obstacle interval from 0 to 24 points. Failed tries per assigned task changed by −0.22, with an interval from −0.422 to −0.067. No measurement was purchased in the main historical run. The observed gain is mainly an ordering result.

**Order sensitivity.** After scoring, we enumerated every possible permutation within each menu. We averaged within task before averaging across tasks. Success was 85% for each baseline and 90% for the fitted order. Failed attempts per task were 0.45, 0.45 and 0.40. This sensitivity check is exploratory. Repeats do not create additional physical evidence. [All orders and leave-one-obstacle results](audit.json)

## Matched coding model on historical trials

In a [separate coding study](archive-coder/README.md), all policies executed the same Qwen3 call first. Each call selects one complete historical program. The paired trial-zero outcome and measured camera features are only available after choosing the exact design. Each selected robot had an original upstream pass. There are eight tasks and five shuffled orders. The result is a finite, retrospective retrieval comparison.

| Arm | Solved | Failed tries / trials | Tries / success | Cost / success |
|---|---:|---:|---:|---:|
| Upstream control | 37 / 40 | 21 / 58 | 1.57 | 2.19 |
| Direct video feedback | 35 / 40 | 23 / 58 | 1.66 | 2.31 |
| Fitted controller | 36 / 40 | 19 / 55 | 1.53 | 2.12 |
| Pre-build score hint | 39 / 40 | 19 / 58 | 1.49 | 2.04 |

Against direct feedback the fitted controller changed success by +2.5 points, paired 95% interval −7.5 to +15. It requested three unavailable measurements. Excluding metadata-only matches and all builds with early duplicate footage gave 27, 26, 27 and 30 solves in table order. The simpler hint saved the same number of failed attempts as fitted feedback and solved more tasks. In the [all-orders comparison](trials/README.md#does-the-video-update-help-after-an-identical-start) the common-start fitted policy solved 90.6% against direct feedback at 93.8%. Letting it choose the initial design raised success to 100%, which pure ranking also achieved. Those figures reuse physical evidence and cannot establish new-build success.

## Matched local coding model

The generative ramp study ran the same Qwen3 0.6B model offline in every arm. It generated executable robot programs in a finite language. Each program specifies rail length, gear pair, start gap and both motors' timed levels. There are 16 complete legal programs, of which 12 passed the independent three-run official judge. A failing proposal returns its real simulator reason to the model. The grammar never marks success in advance. A [native Cross verification](coder/README.md) with the original client, renderer, task and broker independently reproduced all 16 acceptance decisions, including all four stuck programs.

After an accepted proposal, the independent planar engine produces a hidden virtual trial. The direct arm sees a failure class and positions extracted from a virtual 8 Hz view. The active arm also uses a bank of simulated operating conditions, possibly buys a speed observation and recommends a revision or reprogramming. The small text model receives camera measurements, not raw video tokens. It followed 28 of 30 recommendations. The controls have no knowledge of the next candidate's virtual result.

Each of ten operating configurations used the same five seeds. Limits were four model calls, 768 context tokens and 96 new tokens per call, up to four official three-trajectory checks, two virtual attempts and at most one reading. All arms share the same inventory, command semantics, tested grammar and cost ceiling of 2.30. Logical uses are charged separately even when identical calls are cached. Shared preprocessing and its cost are reported below.

| Arm | Solved | Failed tries / tries | Unsuccessful / built chassis | Tries / success | Readings | Cost / success |
|---|---:|---:|---:|---:|---:|---:|
| Upstream judge, no camera | 15 / 50 | 72 / 87 | 35 / 50 | 5.80 | 0 | 3.83 |
| Direct camera feedback | 15 / 50 | 72 / 87 | 35 / 50 | 5.80 | 0 | 3.83 |
| Active feedback | 15 / 50 | 65 / 80 | 49 / 64 | 5.33 | 20 | 4.61 |

The impossibility check used the hidden results **after** policy decisions. In 35 of 50 situations the entire approved language failed. All arms solved the 15 with at least one feasible option. The paired success contrast is identically zero. The active arm wasted 0.28 more chassis per assigned task than direct feedback, with a 95% cell-resampled interval from +0.12 to +0.46. Modeled cost per task increased by 0.236 against direct feedback, with a 95% paired interval from 0.096 to 0.392. A zero success contrast on these cells does not prove equivalence elsewhere.

| Arm | Logical completions / checks | Prompt tokens | Generation evaluation runs | Modeled cost |
|---|---:|---:|---:|---:|
| Control | 187 / 187 | 33,837 | 6,245 | 57.4 |
| Direct | 187 / 187 | 36,103 | 6,210 | 57.4 |
| Active | 180 / 180 | 35,054 | 5,954 | 69.2 |

The 554 logical completions came from 87 distinct model invocations, with 3,859.894 seconds of recorded wall time. Generation evaluation runs are the runtime's counter, not a billable token estimate. Shared offline work included 16 official checks, the 64 × 12 prior and 50 × 12 hidden virtual outcomes. The control does not consult the prior. Prices below are experiment proxies, not compute-inclusive dollars.

[Locked coding plan](CODER_PLAN.md) · [Emitted source](coder/completions.json) · [All episodes and paired intervals](coder/report.json) · [Hidden virtual outcomes](coder/oracle.json)

## Conditional retry with and without measurement

On [twelve new operating configurations](rescue/README.md), conditional
retry solved 28 of 60 assignments with readings and 28 without. Paid
measurements changed 23 retry or stop choices. They added 11 unsuccessful
chassis, all after correct readings in settings where every program
failed. Cost per solve rose from 2.40 to 2.79. The paired 95% interval
for the extra waste was 0 to 0.383 chassis per task. The earlier active
controller solved 29, direct feedback and the upstream control each
solved 26. All started with the same first program per assignment.

The [independent Linux repeat](linux/README.md) solved 29 in both
conditional arms, again with 11 more unsuccessful chassis after sensing.
The [native broker replay](coder/README.md) matched every program decision
across the two studies on both processors. No evidence supports a
general rule that paying for a measurement reduces physical waste.

## Earlier virtual experiments

These studies use the program compiler directly without a language model. Neither uses a historical video to score a new assembly.

**First stress screen.** In 56 of 60 episodes, all six programs had the same outcome. Upstream order solved 30, direct feedback 29 and the learned controller 28. Failed attempts were 62, 63 and 66. Tries per success were 3.07, 3.17 and 3.36. No assay was purchased. The learned-minus-control success difference was −3.3 points with a 95% interval from −10 to 0 points. The first screen charges one unit per try, including a retry. [Worlds](WORLDS.json) · [Ledger](virtual.json)

**Second stress screen.** A 4 × 4 grid of grip and motor scale, with five repetitions, added a physical distinction between changing a program and changing a chassis. The wider set included six additional accepted programs. All four proposed 12-to-20 gear programs stalled under the original judge and stayed in the rejection ledger. The 16 cells have shared perturbations and 12 eligible programs.

| Policy | Solved / 80 | Failed tries / tries | Unsuccessful / built chassis | Tries / success | Readings | Total cost |
|---|---:|---:|---:|---:|---:|---:|
| Upstream order | 31 | 103 / 134 | 72 / 103 | 4.32 | 0 | 109.2 |
| Direct feedback | 38 | 96 / 134 | 76 / 114 | 3.53 | 0 | 118.0 |
| Active | 38 | 79 / 117 | 59 / 97 | 3.08 | 24 | 103.4 |
| Disable extra measurement | 38 | 81 / 119 | 61 / 99 | 3.13 | 0 | 103.0 |
| Disable updating | 29 | 105 / 134 | 51 / 80 | 4.62 | 0 | 90.8 |

The active versus direct change in unsuccessful chassis per task was −0.213 with an interval from −0.513 to +0.075. The paired cost change was −0.183, interval −0.457 to +0.082. The no-update policy used the fewest chassis and also solved the fewest tasks. Abstaining always leaves the task unsolved. [Plan](ACTIVE_PLAN.md) · [Results](active.json) · [Current-rule rechecks](diversity-verdicts.json)

## How to read costs and uncertainty

The second screen and coding studies count a new chassis once per distinct wheelbase and gear set within an episode. Each costs 0.8. A test costs 0.2 even if the same assembly is reused. A measurement costs 0.1. A wasted chassis is one that never succeeds in that episode, including a first chassis replaced before success. A failed test is any unsuccessful attempt. Ratios divide totals by total successes and are undefined at zero. There were no actual purchases.

Interval endpoints are the 2.5th and 97.5th percentiles of paired resamples of whole obstacle groups or operating cells. The archive enumerates all 256 ordered draws of four groups. Larger studies use 4,096 draws. These are descriptive sensitivity intervals with few clusters, fixed seeds, a curated archive and no multiplicity correction. The first six-program screen, expanded screen, coding trial and conditional retry follow-up answer different questions. Do not pool them.

## What would establish a field benefit?

A controlled prospective comparison needs new builds from the three arms, blinded adjudication, randomized run order, common stock and energy state, synchronized native-rate video and logs, and an accounting of actual assembly time, interventions and print failures. Recheck the earlier false passes under independently measured contact, speed and alignment. Use the [field protocol](../docs/field-guide.md). Until then the change in physical waste, transfer of simulator corrections, measured costs and success of all new programs remain unknown.
