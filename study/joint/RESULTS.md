# Repairs under hidden loads

Simulation only. Each engine judged the same 108 load settings on 36 rigs. The engines are paired checks of the same proposals.

The first column of counts includes every assignment. Subsequent columns concern initial failures only. A stop earns no rescue. A wasted rebuild installs one or more springs and fails. False passes count unanimous model passes that fail the judge, out of attempted unanimous passes. Cost includes parts, readings and a miss charge for every failure or stop. All costs use the task's units.

Differences are adaptive minus the listed rule in percentage points of rescues. The 95% percentile intervals use 4,096 paired resamples of entire rigs within families, keeping their loads together. They describe this suite with its fixed family mix. Small groups and identical outcomes can give narrow intervals. Comparisons are descriptive, without a correction for multiple comparisons.

## Box2D

108 initial failures. At least one evaluated choice succeeded on 67 of them. This is a hindsight comparison among submitted choices.

| Rule | All passes | Rescues | Stops | Paid readings | Wasted / built | False / unanimous | Mean cost | Rescue difference [95%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive | 53 | 53 | 41 | 60 | 14 / 65 | 14 / 67 | 28.56 | — |
| balance | 42 | 42 | 61 | 0 | 5 / 44 | 5 / 47 | 31.52 | +10.2 [-2.8, +23.1] |
| bare | 0 | 0 | 0 | 0 | 0 / 0 | 0 / 0 | 40.00 | +49.1 [+38.0, +60.2] |
| commit | 37 | 37 | 64 | 0 | 7 / 42 | 7 / 44 | 31.06 | +14.8 [+5.6, +24.1] |
| direct | 0 | 0 | 0 | 0 | 0 / 0 | 0 / 0 | 40.00 | +49.1 [+38.0, +60.2] |
| first | 42 | 42 | 58 | 96 | 8 / 48 | 8 / 50 | 31.22 | +10.2 [+2.8, +17.6] |
| full | 53 | 53 | 42 | 96 | 13 / 64 | 13 / 66 | 29.52 | +0.0 [+0.0, +0.0] |
| hardware | 7 | 7 | 98 | 0 | 3 / 10 | 3 / 10 | 38.80 | +42.6 [+30.6, +54.6] |
| motor | 2 | 2 | 105 | 0 | 0 / 0 | 1 / 3 | 39.26 | +47.2 [+36.1, +58.3] |
| one | 25 | 25 | 76 | 0 | 7 / 30 | 7 / 32 | 33.58 | +25.9 [+14.8, +37.0] |
| open | 37 | 37 | 64 | 0 | 7 / 42 | 7 / 44 | 31.06 | +14.8 [+5.6, +25.0] |
| plain | 34 | 34 | 16 | 0 | 57 / 89 | 58 / 92 | 36.28 | +17.6 [+7.4, +27.8] |
| point | 46 | 46 | 8 | 0 | 54 / 97 | 54 / 100 | 32.50 | +6.5 [-0.9, +13.9] |
| random | 18 | 18 | 88 | 0 | 2 / 18 | 2 / 20 | 35.58 | +32.4 [+18.5, +46.3] |
| rigid | 35 | 35 | 4 | 0 | 66 / 99 | 69 / 104 | 35.55 | +16.7 [+7.4, +25.9] |
| simple | 0 | 0 | 0 | 0 | 0 / 0 | 0 / 0 | 40.00 | +49.1 [+38.0, +60.2] |

Adaptive rescues by family, including stops in the denominator, were compliant 6/6, damaged 5/24, high 6/24, left 12/24, offset 3/6, short 21/24. Another rule rescued 5 of the loads where adaptive stopped.
Adaptive rescued all failed loads on 15/36 eligible rigs. Weighting these rigs equally gives 55.6% rescued, versus 49.1% with equal weight per failed load.

Holding decisions fixed and varying the failure charge, the lowest observed mean costs came from motor at 0.25× (9.81) · adaptive at 1× (28.56) · adaptive at 4× (89.67).

## MuJoCo

108 initial failures. At least one evaluated choice succeeded on 66 of them. This is a hindsight comparison among submitted choices.

| Rule | All passes | Rescues | Stops | Paid readings | Wasted / built | False / unanimous | Mean cost | Rescue difference [95%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive | 53 | 53 | 41 | 60 | 14 / 65 | 14 / 67 | 28.56 | — |
| balance | 42 | 42 | 61 | 0 | 5 / 44 | 5 / 47 | 31.52 | +10.2 [-2.8, +23.1] |
| bare | 0 | 0 | 0 | 0 | 0 / 0 | 0 / 0 | 40.00 | +49.1 [+38.0, +60.2] |
| commit | 37 | 37 | 64 | 0 | 7 / 42 | 7 / 44 | 31.06 | +14.8 [+5.6, +24.1] |
| direct | 0 | 0 | 0 | 0 | 0 / 0 | 0 / 0 | 40.00 | +49.1 [+38.0, +60.2] |
| first | 42 | 42 | 58 | 96 | 8 / 48 | 8 / 50 | 31.22 | +10.2 [+2.8, +17.6] |
| full | 53 | 53 | 42 | 96 | 13 / 64 | 13 / 66 | 29.52 | +0.0 [+0.0, +0.0] |
| hardware | 7 | 7 | 98 | 0 | 3 / 10 | 3 / 10 | 38.80 | +42.6 [+30.6, +54.6] |
| motor | 2 | 2 | 105 | 0 | 0 / 0 | 1 / 3 | 39.26 | +47.2 [+36.1, +58.3] |
| one | 25 | 25 | 76 | 0 | 7 / 30 | 7 / 32 | 33.58 | +25.9 [+14.8, +37.0] |
| open | 37 | 37 | 64 | 0 | 7 / 42 | 7 / 44 | 31.06 | +14.8 [+5.6, +25.0] |
| plain | 35 | 35 | 16 | 0 | 57 / 89 | 57 / 92 | 35.91 | +16.7 [+7.4, +26.9] |
| point | 45 | 45 | 8 | 0 | 55 / 97 | 55 / 100 | 32.87 | +7.4 [+0.0, +14.8] |
| random | 18 | 18 | 88 | 0 | 2 / 18 | 2 / 20 | 35.58 | +32.4 [+18.5, +46.3] |
| rigid | 35 | 35 | 4 | 0 | 66 / 99 | 69 / 104 | 35.55 | +16.7 [+7.4, +25.9] |
| simple | 0 | 0 | 0 | 0 | 0 / 0 | 0 / 0 | 40.00 | +49.1 [+38.0, +60.2] |

Adaptive rescues by family, including stops in the denominator, were compliant 6/6, damaged 5/24, high 6/24, left 12/24, offset 3/6, short 21/24. Another rule rescued 4 of the loads where adaptive stopped.
Adaptive rescued all failed loads on 15/36 eligible rigs. Weighting these rigs equally gives 55.6% rescued, versus 49.1% with equal weight per failed load.

Holding decisions fixed and varying the failure charge, the lowest observed mean costs came from motor at 0.25× (9.81) · adaptive at 1× (28.56) · adaptive at 4× (89.67).

## Where the engines disagree

All attempts, including any initially successful runs. The final column is a subset of joint failures. Even agreement between both judges gives no physical success label.

| Rule | Both pass | Box2D only | MuJoCo only | Both fail | Both reject a unanimous forecast |
|---|---:|---:|---:|---:|---:|
| adaptive | 53 | 0 | 0 | 14 | 14 |
| balance | 42 | 0 | 0 | 5 | 5 |
| bare | 0 | 0 | 0 | 108 | 0 |
| commit | 37 | 0 | 0 | 7 | 7 |
| direct | 0 | 0 | 0 | 108 | 0 |
| first | 42 | 0 | 0 | 8 | 8 |
| full | 53 | 0 | 0 | 13 | 13 |
| hardware | 7 | 0 | 0 | 3 | 3 |
| motor | 2 | 0 | 0 | 1 | 1 |
| one | 25 | 0 | 0 | 7 | 7 |
| open | 37 | 0 | 0 | 7 | 7 |
| plain | 34 | 0 | 1 | 57 | 57 |
| point | 45 | 1 | 0 | 54 | 54 |
| random | 18 | 0 | 0 | 2 | 2 |
| rigid | 35 | 0 | 0 | 69 | 69 |
| simple | 0 | 0 | 0 | 108 | 0 |


## Sensitivity and work

* box · 0 of 24 workpiece rigs had an opening angle difference above 0.00001 rad between any load and the unloaded repeat. Halving the step to 0.5 ms changed 0 method outcomes, including 0 adaptive outcomes.
* mj · 0 of 24 workpiece rigs had an opening angle difference above 0.00001 rad between any load and the unloaded repeat. Halving the step to 0.5 ms changed 1 method outcomes, including 0 adaptive outcomes.

Mean prior-fit and search plus verification trajectories per rig follow. These are simulator counts, not equal time. The four gauge policies reuse candidates. Search allows 1,536 trajectories plus audit checks on each possible response. The elapsed-time fields in the raw receipt include shared fitting only for gauge policies, so are unsuitable for timing comparisons.

* adaptive · 1776.0 + 1545.4
* balance · 1776.0 + 1535.3
* bare · 0.0 + 0.0
* commit · 1776.0 + 1535.1
* direct · 0.0 + 0.0
* first · 1776.0 + 1553.1
* full · 1776.0 + 1547.1
* hardware · 1776.0 + 1505.3
* motor · 1776.0 + 1530.0
* one · 1776.0 + 1533.9
* open · 1776.0 + 1535.1
* plain · 624.0 + 1543.1
* point · 624.0 + 1536.9
* random · 1776.0 + 1532.8
* rigid · 0.0 + 1537.0
* simple · 0.0 + 0.0

## Paired loads after review

These are 24 fresh parameter draws in four familiar families, each with an early and a late contact. Both workpieces give the same reading at the midpoint. In the choice condition a different measurement can distinguish them. The planner chose the same gauge before and after review. The fixed condition forces the midpoint. See [the registration](REVIEW.md).

| Judge | Gauge | Release check | Rescues / 48 | Wasted / built | Stops | Mean cost | Extra simulations |
|---|---|---|---:|---:|---:|---:|---:|
| Box2D | choice | original | 12 | 1 / 13 | 35 | 35.03 | 0.0 |
| Box2D | choice | review | 10 | 1 / 11 | 37 | 36.13 | 108.8 |
| Box2D | fixed | original | 8 | 0 / 8 | 40 | 37.74 | 0.0 |
| Box2D | fixed | review | 8 | 0 / 8 | 40 | 37.74 | 22.8 |
| MuJoCo | choice | original | 12 | 1 / 13 | 35 | 35.03 | 0.0 |
| MuJoCo | choice | review | 10 | 1 / 11 | 37 | 36.13 | 108.8 |
| MuJoCo | fixed | original | 8 | 0 / 8 | 40 | 37.74 | 0.0 |
| MuJoCo | fixed | review | 8 | 0 / 8 | 40 | 37.74 | 22.8 |

Extra simulations are the mean additional stress rollouts per decision including stops. Search and gauges are fixed. Differences are revised minus original. Rescue and waste are percentage points per assignment. Cost is in task units. Intervals are 95% paired percentiles from 4,096 resamples of whole machines.

* Box2D choice · rescue -4.2 [-10.4, +0.0], waste +0.0 [+0.0, +0.0], cost +1.1 [+0.2, +2.3].
* Box2D fixed · rescue +0.0 [+0.0, +0.0], waste +0.0 [+0.0, +0.0], cost +0.0 [+0.0, +0.0].
* Box2D · 1 late opening traces differed from their early partner by more than 0.00001 rad. 1 of the 48 opening motions touched the paddle.
* MuJoCo choice · rescue -4.2 [-10.4, +0.0], waste +0.0 [+0.0, +0.0], cost +1.1 [+0.2, +2.3].
* MuJoCo fixed · rescue +0.0 [+0.0, +0.0], waste +0.0 [+0.0, +0.0], cost +0.0 [+0.0, +0.0].
* MuJoCo · 1 late opening traces differed from their early partner by more than 0.00001 rad. 1 of the 48 opening motions touched the paddle.
