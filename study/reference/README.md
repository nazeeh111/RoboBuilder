# Two published acceptances failed twice

The [original self-test](https://github.com/nazeeh111/RoboBuilder/actions/runs/52338276042)
reproduced **8 of 10** historical Cross verdicts. The test itself exited
with failure. All seven original smoke tests passed, including the
original print fixture. The published records are unchanged.

Use one Opus 5.5 Cross program for level 1 of every course, selected by
`tests/selftest.py --quick`. Each design undergoes the original validation
and review followed by plain, 1 mm lateral offset and 50 ms delayed
command runs. Apply each submission's historical rules. A match here
means the acceptance repeats. It does not require exact agreement of
plain crossing times.

| Course | Published s | New plain s | New verdict | Physical try 0 |
|---|---:|---:|---|---|
| Ramp | 2.410 | 2.410 | Pass | Crossed |
| Gap | 2.570 | 2.570 | Pass | Crossed |
| Bridge | 4.160 | 4.160 | Pass | Crossed |
| Rope | 6.409 | 6.419 | Pass | Missing |
| Steps | 3.440 | 3.440 | Pass | Failed |
| Bumps | 3.230 | 1.579 to failure | Failed plain | Crossed |
| Seesaw | 3.950 | 3.970 | Pass | Crossed |
| Drop gap | 6.889 | 6.899 | Pass | Crossed |
| Wall | 2.890 | 2.920 | Failed offset | Failed |
| U-turn | 6.209 | 6.779 | Pass | Crossed |

A [second clean Ubuntu runner](https://github.com/nazeeh111/RoboBuilder/actions/runs/52358475284)
repeated all three trajectories for each disagreement. It used Python
3.12.16, MuJoCo 3.12.0, NumPy 2.5.3, the released learned parameters
and the same stud spread seed, 0. Reported mass matched the reference
in both cases.

* **Bumps** released `strip_r/r1R_r` at 1.579 s in the plain and delayed
  runs. The offset run crossed in 3.200 s. All three filmed attempts
  crossed.
* **Wall** released `r_mot/r_dB2` at 2.630 s in the offset run. Plain
  and delayed crossed in 2.920 and 2.930 s. All three filmed attempts
  failed.

We repeated the failing plain and offset trajectories with Python process
hash seed 117. The reported time, maximum progress, failure reason and
verdict were unchanged. These checks do not identify the reason for the
difference from the authors. We have preserved the original simulator.
There is no evidence here to justify a change to joint strength, friction
or the rules.

## Physical comparison on the same ten identities

Try zero exists for nine. The Opus rope recordings begin at index 2.
The [individual trial tables](../trials/README.md) bind the exact design
and program for all ten. The Ramp videos also appear in the authors'
early collection. The other nine have no exact hash overlap there.

Among the nine known first takes the published verdicts produced two
false passes. The fresh verdicts produced one false pass and one missed
crossing. Removing the early overlap leaves the same error counts on
eight robots. On the four reserved courses alone the fresh verdicts made
two errors compared with one for the published verdicts. A lower false
pass count alone would conceal the Bumps miss. This is a small selected
check of once-accepted outputs, not a benchmark-wide reproduction rate.

## Remove the disputed designs and choose again

The historical benchmark remains tied to the original acceptance ledger.
As a sensitivity analysis, drop both disputed acceptances from the pool,
retain all assigned tasks and recompute their legal slates, shared
shuffles, prompts, actions and losses. Wall is a development obstacle
and was absent from the reserved menu. Excluding the Bumps success leaves
12 false passes among 34 matched gallery designs and 12 among 28 known
first attempts. In the strict first-attempt subset, 11 of 22 were false
passes. The [grip intervention](../RESULTS.md#direct-intervention-on-the-simulator)
used other robots.

| Common first program, 40 replays | Original solves | Revised solves | Original failures / attempts | Revised failures / attempts | Revised cost |
|---|---:|---:|---:|---:|---:|
| Upstream control | 37 | 37 | 21 / 58 | 22 / 59 | 82.320 |
| Direct camera | 35 | 35 | 23 / 58 | 24 / 59 | 82.260 |
| Fitted feedback | 36 | 36 | 19 / 55 | 20 / 56 | 77.870 |
| Pre-build hint | 39 | 39 | 19 / 58 | 20 / 59 | 80.630 |

The [rerun](https://github.com/nazeeh111/RoboBuilder/actions/runs/52360424339)
used nine new responses to changed requests. The code checks that every
unaffected task is identical. No arm had previously selected the disputed
design in this sample. Removing it still changed the shuffles and the
prompts, leading to one additional failed attempt per arm. Fitted minus
direct success remains +2.5 percentage points, paired 95% interval
−7.5 to +15.0. The corresponding change in failures per assigned task
remains −.100 [−.200, 0]. The 40 replays use eight recorded tasks with
five ordering seeds. There is no new physical observation.

## Replay

`python checks/reference_audit.py` checks the join and `python checks/unstable.py`
replays the sensitivity offline. For live checks use the
[reproduction guide](../../docs/reproduce.md). The reference workflow
continues to propagate upstream self-test failures. The drift workflow
measures numerical results and checks their completeness. The follow-up job completed successfully and recorded both rejections.

[Quick test](quick.json) · [Stability plan](PLAN.md) ·
[Repeated trajectories](recheck.json) · [Physical join](paired.json) ·
[Calls](additional.json) · [Full selection sensitivity](sensitivity.json)
