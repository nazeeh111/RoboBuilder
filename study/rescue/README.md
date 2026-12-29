# When should the controller pay for a reading?

**In this simulated retry test, measuring made the same number of solves
more expensive.** On the Mac, the conditional controller solved 28
assignments with or without the sensor. It spent 10.9 additional cost
units with the sensor and left 11 more unsuccessful chassis. All eleven
replacement decisions followed correct readings.

The [plan](../RESCUE_PLAN.md) and [original
runner](https://github.com/nazeeh111/RoboBuilder/commit/f0a716853440730da43f3f89c65670b4b4f9fcc8)
reserved twelve operating configurations with five repeats each. The
same Qwen3 0.6B model wrote a program in the same constrained language
in all five arms. Every assignment used a common first call, a 29-part
stock robot, the [original Cross test](../coder/README.md), the same
limits and the same hidden C++ operating conditions. A virtual camera
supplied the failure class and timing. We ran no physical trials.

## Matched results on the primary Mac CPU

| Policy | Solved / 60 | Failed tests / all tests | Unsuccessful / built chassis | Readings | Tests per solve | Cost | Cost per solve |
|---|---:|---:|---:|---:|---:|---:|---:|
| Upstream control | 26 | 70 / 96 | 34 / 60 | 0 | 3.69 | 67.2 | 2.58 |
| Direct feedback | 26 | 70 / 96 | 34 / 60 | 0 | 3.69 | 67.2 | 2.58 |
| Earlier active controller | 29 | 63 / 92 | 42 / 71 | 20 | 3.17 | 77.2 | 2.66 |
| Conditional retry | 28 | 65 / 93 | 43 / 71 | 27 | 3.32 | 78.1 | 2.79 |
| Conditional retry without measurement | 28 | 68 / 96 | 32 / 60 | 0 | 3.43 | 67.2 | 2.40 |

All tests in this table are virtual attempts by robots the upstream
judge accepted. A failed test is therefore a simulated pass that failed
on the second engine. The C++ outcome is a stress test. It cannot label a
physical build. A chassis costs 0.8 units and each attempt 0.2. A reading
is billed separately at 0.1. Including diagnostics adds 27 tests in the
conditional arm, bringing the count to 120 or 4.29 tests per solve.
The earlier active arm used 112 including diagnostics, or 3.86 per solve.
A chassis counts as unsuccessful only if none of its attempts worked.

Compared with direct feedback, conditional retry solved two more tasks
and left nine more unsuccessful chassis. The paired 95% interval for the
success gain was 0 to 10 percentage points. The difference in unsuccessful
chassis per assignment was +0.15, interval −0.033 to +0.367. Compared
with retry without measurement, the results agreed on all sixty tasks.
The interval for extra wasted chassis per assignment was 0 to +0.383.
The interval for extra cost was +0.027 to +0.362. These are percentiles
from 4,096 paired resamples of whole operating configurations. Twelve
configurations cannot establish equivalence across arbitrary new ones.

## Follow a failure

The controller kept only prior simulator settings in which the first
program also failed, then weighted them using the observed failure cue
and the approach frame. It could pay for one of three bins of speed or
grip. It restricted the next program to alternatives expected to be
worth their cost. The two conditional arms used identical rules except
for the availability of a reading.

Twenty-four first attempts passed. Of the remaining 36, four could be
rescued by reprogramming, one required a different chassis and 31 had no
successful option among the 12 approved programs. These facts became
available to the analyst only after choices were recorded. There were
19 grip readings and eight speed readings. Twenty-six of 27 reported the
correct bin. Readings changed the allowed choices 25 times and changed
the selected retry or stop 23 times. They changed zero task outcomes.
All 11 replacements went to settings where no available program worked.

* In setting 3, seed 283, a correct high-grip reading raised the estimated
  success chance of the 112 mm `d3` program from 16.3% to 30.5%. It became
  the only allowed choice. None of the programs could succeed there.
* In setting 4, seed 283, a correct middle-grip reading cut the estimate
  for that same program from 21.7% to 4.2% and removed it from the menu.
  Only `d3` and `d5` on the 112 mm chassis passed. Conditional retry with
  the reading selected 96 mm `d4`. Without it the controller selected
  96 mm `d0`. Both failed. The earlier active controller chose 112 mm
  `d3` and succeeded. A correct sensor can expose a wrong model.

Open the **Why did a correct reading lead to a failed build?** section
in the evidence viewer. Change the setting and seed to inspect the
estimated probabilities before and after the reading. Reveal the
unselected outcomes separately. This is a post-study explanation of fixed
decisions. Hindsight labels do not enter the controller.

## Model costs, resumes and the independent repeat

| Policy | Logical calls and checks | Prompt tokens | Generation evaluation runs | One remaining option |
|---|---:|---:|---:|---:|
| Upstream control | 216 | 38,573 | 7,228 | 0 |
| Direct feedback | 216 | 40,729 | 7,181 | 0 |
| Earlier active | 212 | 40,691 | 7,030 | 0 |
| Conditional retry | 213 | 39,459 | 7,071 | 27 |
| Without measurement | 216 | 40,333 | 7,173 | 12 |

The last column counts times the conditional filter determined the full
retry. In other cases Qwen3 could choose. No malformed outputs occurred.
The 1,073 logical calls used 146 distinct response keys, twenty shared
with the original Mac run. The 126 fresh completed calls took a combined
67,939.232 seconds under variable host load. That sum excludes pauses,
incomplete calls and reuse. The run resumed from completed responses
after interruptions. One process deadline was increased from 240 to
1,200 seconds after a timeout. The model, token limits, thread count,
grammar, prompts and seeds were held fixed. Replay checks every key.

On the [separate Linux CPU](../linux/README.md) the conditional arms
both solved 29 tasks, leaving 43 versus 32 unsuccessful chassis. In
setting 4, seed 283, Linux began with a different program. Both
conditional arms selected the working 112 mm `d3`. The operating settings
were shared. These sensitivity results are not additional independent
units. The [shorter-platform study](../agreement/README.md) was motivated
by the Linux results while the Mac execution was still running.

[All 300 episodes](report.json) · [Calls](completions.json) ·
[C++ outcomes](oracle.json) · [Decision audit](diagnosis.json) ·
[Independent counts](../independent.json) · [Intervals](../recount.json)
