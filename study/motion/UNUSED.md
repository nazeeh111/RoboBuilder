# Was a different brake time worth trying?

**Every one of the 26 recoverable simulated restarts was recovered by the
camera.** On the remaining 12 no candidate recorded a hold. These
statements are confined to the five screened programs in the
[preloaded brake experiment](PRELOAD.md). Some failed simulations
diverged. They remain recorded failures with unknown physical outcomes.

[Download MotionStudy.zip](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/repair/MotionStudy.zip) · [Every timing](unused.csv) · [Summary by case](unused-results.json) · [Audit plan](UNUSED_PLAN.md)

![Five screened times for every failed start and the wheel-centre margin over time](../../docs/figures/timing-audit.jpg)

Open **TimingAudit.html** from the archive. Choose a cell to see
when the brake arrived, then drag through the 100 Hz support record.
**Camera wins** selects the four cases where the interval reader
rescued a failure that direct feedback missed. The dot marks the
actual precommitted choice. Compare **Camera time** with **Direct
correction** on the same row. The 103 extra outcomes appear only here
and in the evaluation records. They are never passed to the controller.

## All five times on every failed start

The original paired runs had already exercised 87 distinct case and
program pairs. For matching programs we required the same design,
delivered motor events, crossing, hold, support summary and pose hash.
[The separate audit](../../checks/motion/unused.py) ran exactly the
remaining 103 combinations once. There are 190 distinct combinations
on 38 failed starts. This work is additional to the one-retry budgets.
The 38 starts share 19 conditions. They are not 38 independent drawings.

| Times that held | Restarts | Implication inside this menu |
|---:|---:|---|
| 0 | 12 | No observed timing rescue. Investigate the failure before spending another trial. |
| 1 | 8 | Only a single screened time held. |
| 2 | 5 | Two times held. |
| 3 | 1 | Three times held. |
| 4 | 2 | Four times held. |
| 5 | 10 | A simple repeat also held. |

Of the 190 combinations, 79 held, 65 crossed without holding, 39
stayed short and seven diverged. The interval reader recovered all 26
cases with a measured hold. The single-line reader did too. Nineteen
cases had an option that met the additional last-second margin and
height requirements. The camera choices also met that diagnostic in
19. No count is a claim that the menu or the motion model is optimal.

## A stop reason matters more than a sixth guess

Six of the twelve unresolved cases in the ten-second experiment lost
support at the **same recorded time before either motor braked** on
all five schedules. Four cases stayed stuck at every time. In two
P96 cases a late numerical failure prevented complete analysis of
one or more trajectories.

| Setting | Layout | First support loss at the earliest setting | Earliest delivered brake | Difference | Ten-second evidence |
|---|---|---:|---:|---:|---|
| 20.3° · 00 | P88, P96 | 2.590 s | 2.907 s | 317 ms | All five times on both |
| 24.8° · 00 | P88 | 2.850 s | 2.945 s | 95 ms | All five |
| 24.8° · 00 | P96 | 2.870 s | 2.945 s | 75 ms | Four complete, one divergence |
| 24.8° · 01 | P88 | 2.640 s | 2.906 s | 266 ms | All five |
| 24.8° · 01 | P96 | 2.660 s | 2.906 s | 246 ms | All five |
| 27.3° · 05 | P88 | 2.770 s | 2.868 s | 98 ms | All five |
| 27.3° · 05 | P96 | 2.780 s | 2.868 s | 88 ms | One complete, four divergences |

The first column uses nominal angle and paired setting index. Timings
are sampled on different clocks. Support is checked every 10 ms.
Actuator times are recorded in milliseconds. These differences do
not measure a physical camera latency.

A [separate check](PREFIX_PLAN.md) stopped after 3.4 s and retained
[40 runs](prefix-results.json). Six groups had identical pre-brake
position bytes across their five programs and the same measured
loss. Two groups had a numerical reset in five runs in total. The
engine returned no goal time, so those five exports contained no
goal-aligned samples. The check remains **six of eight**.

For the [two remaining cases](EARLY_PLAN.md), ten additional captures
stopped 3 ms before the earliest previous brake and saved all wheel
positions from GO. At a given setting the five programs produced
identical bytes in each short capture. No brake fired. The earlier
reference goal times locate edge exits at 2.87 and 2.78 s. However,
the shorter runs supplied **no independent goal time**. Their
positions were also not byte-identical to those of the earlier job.
The [strict confirmation](early-results.json) is therefore **zero
of two**. These reevaluations do not repair the missing final records
or change any original score.

For this simulator, a later command cannot undo support already lost.
Measure approach speed and the actual delivery time before considering
a different drive program. On a stuck machine, inspect the mounts,
gear motion and grip. On a numerical failure inspect solver stability
and keep the grade unresolved. These are reasons to investigate.
No result here authorizes a physical operation or says that an
unscreened command, a new build or a changed course would fail.
