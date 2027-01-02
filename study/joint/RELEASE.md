# Release check on unfamiliar joints

Of 48 simulated failures, the release rescued **24** and wasted **two rebuilds**. Both judges returned the same counts. There are 24 new machine draws with two workpieces each. This is the fourth simulation split. The previous three informed development. The [protocol](TOLERANCE.md), [filed choices](tolerance/Branches.zip), [worlds](tolerance/worlds.json) and [grades](tolerance/Grades.zip) cover all attempts.

| Engine | Rule | Rescued | Stopped | Wasted / built | Spring limits | Attempts per rescue | Mean cost |
|---|---|---:|---:|---:|---:|---:|---:|
| Box2D | Initial search | 12 | 31 | 5 / 17 | 2 | 1.42 | 35.60 |
| Box2D | Resynthesis | 27 | 18 | 3 / 30 | 1 | 1.11 | 28.48 |
| Box2D | Veto only | 7 | 41 | 0 / 7 | 0 | 1.00 | 37.56 |
| Box2D | Release | 24 | 22 | 2 / 26 | 0 | 1.08 | 29.89 |
| MuJoCo | Initial search | 12 | 31 | 5 / 17 | 2 | 1.42 | 35.60 |
| MuJoCo | Resynthesis | 27 | 18 | 3 / 30 | 1 | 1.11 | 28.48 |
| MuJoCo | Veto only | 7 | 41 | 0 / 7 | 0 | 1.00 | 37.56 |
| MuJoCo | Release | 24 | 22 | 2 / 26 | 0 | 1.08 | 29.89 |

**Original** uses the first search. **Nominal** adds the wider release check and the search for complementary springs after a stop. **Veto** also withholds plans that could exceed spring ratings at 7% extra stiffness. **Release** tries to replace such plans using a lower allowable nominal force. All use the same gauge reading if requested. It is idealized, obtained at a cost on a separate fixture. Attempts count simulated changes and exclude probes. A stop earns no success. A waste is a failed rebuild per assignment. Cost includes parts, probes and 40 task units per miss or stop.

The methods have different compute allowances. Compared to veto, the release can use another 3,072 model-program runs and up to eight checks across the stress set on each withdrawn plan. Compare the [matched restart](FINAL.md) for a similar search ceiling. A nominal part marked too close to its limit may still have succeeded in a particular draw. The screen sacrifices some successes.

Differences are release minus each comparator, in percentage points per assignment for rescue and waste and task units for cost. Brackets are 95% paired percentile intervals, 4,096 resamples of the 24 whole machines. Families follow the development generator. These tests give no estimate of hardware reliability.

* Box2D · 28 paid readings per method. The original arm touched the workpiece in 1 of 48 loaded trials. All planners saw the free stroke.
* Box2D vs original · rescue +25.0 [+6.2, +43.8], waste -6.2 [-18.8, +7.6], cost -5.7 [-11.4, +0.0].
* Box2D vs nominal · rescue -6.2 [-20.8, +6.2], waste -2.1 [-12.5, +10.4], cost +1.4 [-2.9, +6.3].
* Box2D vs veto · rescue +35.4 [+18.8, +54.2], waste +4.2 [+0.0, +12.5], cost -7.7 [-12.4, -2.7].
* MuJoCo · 28 paid readings per method. The original arm touched the workpiece in 1 of 48 loaded trials. All planners saw the free stroke.
* MuJoCo vs original · rescue +25.0 [+6.2, +43.8], waste -6.2 [-18.8, +7.6], cost -5.7 [-11.4, +0.0].
* MuJoCo vs nominal · rescue -6.2 [-20.8, +6.2], waste -2.1 [-12.5, +10.4], cost +1.4 [-2.9, +6.3].
* MuJoCo vs veto · rescue +35.4 [+18.8, +54.2], waste +4.2 [+0.0, +12.5], cost -7.7 [-12.4, -2.7].
