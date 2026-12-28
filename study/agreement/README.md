# Fewer attempts on shorter landings

The two-model policy solved 17 of 60 new virtual tasks in 80 attempts.
The previous conditional policy without an extra reading also solved 17,
using 106 attempts. Both left 43 unsuccessful chassis. **The reduction was
26 virtual tests. There was no additional saving in chassis against that
simpler policy.** Both solved exactly the same tasks.

## Learn what has transferred between simulations

We observed that buying a grip or speed reading could make a controller
pay for a replacement in a setting where all programs failed. We locked
a [new range of landing lengths](../AGREEMENT_PLAN.md) before fitting
a response to that problem. The previous planar and spatial numerical
studies became development data for this experiment. We did not refit
the historical probability model or use reserved physical labels.

For each possible first program, keep the simulated conditions that
reproduce its failure. Estimate the chance that each other program
succeeds under those conditions. Give more weight to matching camera
timings and optionally to matching failure types. Split by operating
configuration, keeping all programs and seeds from the excluded cell
together. Choose the kernel with the lowest cross-validated squared
error within each simulator.

| Development engine | Timing scale | Weight when failure type differs | Mean held-cell error |
|---|---:|---:|---:|
| Planar C++ | 1 frame | 0.1 | .1672 |
| Spatial MuJoCo, 1 ms | 1 frame | 1.0 | .0799 |

At 8 Hz one frame spans 125 ms. Both models selected the sharpest time
scale tested. In the spatial model a matching failure type added no
weight. Nine of the twelve development cells provided a failure anchor
in each engine. These are development estimates of performance on other
virtual programs, with no physical accuracy guarantee. The short timing
scale makes the result particularly sensitive to a one-frame error.

The controller uses the lower of the two success estimates. It values
one success at five units, a trial at 0.2, a new chassis at 0.8 and a
sensor reading at 0.1. An eligible alternative must have positive
value. A reading needs positive expected net benefit in both engines.
The [implementation](../../forge/agreement.py) logs the two predictions,
the chosen minimum and the value of each possible reading.

## Final virtual comparison

Before generating new outcomes we fixed the [program and fitted
model](https://github.com/nazeeh111/RoboBuilder/commit/848bb40)
and the [reserved geometries](https://github.com/nazeeh111/RoboBuilder/commit/75cba732e291bb1b90458ca6ae536d75c1b97aff).
The landing is 50 to 85 mm shorter than the nominal platform. Every
training world lost at most 45 mm. The new test consists of 12 cells,
five seeds and all twelve approved programs. The physical evidence
from the original gallery is never used as a verdict for a new design.

| Policy | Solved | Failed tries / tries | Wasted / built chassis | Tries / success | Readings | Cost / success |
|---|---:|---:|---:|---:|---:|---:|
| Upstream control | 15 | 95 / 110 | 45 / 60 | 7.33 | 0 | 4.67 |
| Direct feedback | 14 | 96 / 110 | 46 / 60 | 7.86 | 0 | 5.00 |
| Active feedback | **18** | 81 / 99 | 54 / 72 | 5.50 | 18 | 4.40 |
| Conditional retry | 17 | 83 / 100 | 50 / 67 | 5.88 | 28 | 4.49 |
| Conditional without reading | 17 | 89 / 106 | 43 / 60 | 6.24 | 0 | 4.07 |
| Two-model agreement | 17 | **63 / 80** | **43 / 60** | **4.71** | 0 | **3.76** |
| Agreement without reading | 17 | 63 / 80 | 43 / 60 | 4.71 | 0 | 3.76 |

Each arm uses the same first proposal per task and seed. The coding
model writes a finite program, subject to the unchanged original gate,
up to four calls, four official checks and two attempts. Each attempt
is a false simulated pass if the approved program fails the hidden
3D stress test. The two-model policy therefore has 63 / 80 virtual
false passes. The fraction depends on its decision to stop.

Only ten first tries succeeded. Under agreement, 20 of the remaining
50 received a timing change and seven of these succeeded. The policy
stopped on 30. Four of those had a successful alternative somewhere in
the simulated library. In 39 of the 60 settings no approved option
succeeded. These facts are checked **after** decisions. The controller
never sees unchosen outcomes.

The policy requested no extra measurements or new chassis on these
settings. Each of the 20 continuations had only one permissible code.
The constrained model supplied the common first program. The compiler
effectively determined the subsequent action. The ablation without
measurements is consequently identical. This study does not show that
the controller knows when real measurement or fabrication would help.

| Agreement minus comparator | Success, percentage points | Wasted chassis per task | Attempts per task | Proxy cost per task |
|---|---:|---:|---:|---:|
| Direct | +5.0 [0, +13.3] | −.050 [−.133, 0] | −.500 [−.750, −.250] | −.100 [−.150, −.050] |
| Conditional without reading | 0 [0, 0] | 0 [0, 0] | −.433 [−.683, −.183] | −.087 [−.137, −.037] |
| Active | −1.7 [−5, 0] | −.183 [−.300, −.083] | −.317 [−.533, −.117] | −.253 [−.398, −.118] |

Brackets are paired descriptive 95% intervals from 4,096 resamples of
whole cells. The active arm rescued one more case at higher modeled
cost. No policy dominates every measure. The inference and physics
limits are matched. The modeled cost omits compute. Fitting the two-model
policy reused 1,440 old virtual trials. Evaluating the final policy bank
required 720 new trajectories plus 144 shorter-step checks. There were
176 distinct completion keys including 21 reused responses and 155 new
ones taking 568.667 s. See the raw ledger for logical use by arm.

## Numerical limits

At 0.5 ms there were 135 passes, 364 stalls and 221 overruns among all
720 programs and conditions. A 0.25 ms check changed four verdicts out
of 144, 14 marker times and seven camera cues. The changed verdicts were
three stalls turning into passes in deck00 and one pass becoming an
overrun in deck01. Retain this uncertainty when interpreting small
policy contrasts. The new platform lengths test numerical transfer only.
The spatial development and evaluation data come from related approximations.

### Could a smaller time step change the decision?

We ran every policy again on one seed from each of the twelve cells.
Keeping the original programs fixed changed **four solves to three**
for every policy. Each chose the same second program,
`pair-96-8x24-d0`, on `deck01/117`. This changed from a stop on the
platform to an overrun. None of the three newly successful programs
were selected. This is one shared reversal across seven policies.

For an adaptive replay we recomputed the camera cue and let every
controller choose again. Nine first-try tracks changed per policy.
We retrieved existing responses only for identical model requests and
[ran the model](https://github.com/nazeeh111/RoboBuilder/actions/runs/52339495367)
for [eight new ones](fine-calls.json). All 84 policy episodes could
then be replayed. The programs chosen were unchanged, leaving all seven
policies at **3 of 12**. This checks a numerical sensitivity on a
subset. It cannot establish convergence for the other 48 cases.
[Bounds before additional calls](step-sensitivity.json) ·
[Adaptive replay](fine-replay.json)

[Run](https://github.com/nazeeh111/RoboBuilder/actions/runs/52323838938) ·
[Fit and all folds](fit.json) · [Program outcomes](oracle.json) ·
[Spot checks](half.json) · [Paired ledger](report.json) ·
[Additional model replies](additional.json)

Use `python checks/learn_agreement.py` and `python checks/agreement_eval.py`
to reproduce the calculation without a model download. For an interactive
example, run `python -m forge lab --scene load --agreement --out out/consensus`
and open `out/consensus/index.html`. This demonstration uses the C++ rig
and a deterministic choice among eligible programs. The scored short-deck
study uses the 3D rig and the constrained coding model instead.
