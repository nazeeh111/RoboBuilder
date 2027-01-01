# Can one recording predict a different servo setting?

**One low-gain trace helped forecast motion. Choosing the highest proportional gain matched the five-degree recovery count.** On 179 held physical recordings our primary predictor got the direction of every change in mean tracking error right. It still incorrectly predicted two passes and one failure at five degrees. The software chose among settings already tested by the experimenters. That menu may omit severe failures or better settings. No new robot, spring, program or repair was tested on hardware.

[Registration](PLAN.md) · [Methods](PHYSICAL.md) · [Predictions filed before grading](https://github.com/nazeeh111/RoboBuilder/commit/a32b08e4187c56374a690c9858e35e2299d1e004) · [All outcomes, choices and references](Predictions.zip)

## What the system saw

Each trial starts with one low-gain command and angle record, the drawing and candidate settings. A bounded search retains 16 competing drive models. To predict another gain, **transport** estimates how the new feedback loop would change the residual motion left unexplained by each model. It takes the median corrected angle at each time. The ensemble omits this correction. The scaling baseline adjusts tracking error by the ratio of old to new proportional gain (P). Each fitted family gets 624 simulations per fit. The matched comparison, including probes and both tasks, used 91,878 simulations on transfer and 65,022 on last. Scaling and highest P require none.

The [three source archives](PLAN.md#reserve-before-fitting) contain 755 raw logs and 489 processed copies. Excluding copies and 325 off-profile logs left 430 unique six-second command and angle pairs at 100 Hz. Exact duplicates were checked by content, with no near-duplicate exclusion. All passed the completeness check. The split keeps all settings on each rig together. Development used 186 pairs including 138 prediction targets. The 244 held pairs include 179 targets, 62 primary references and three other low-setting repeats. Nine changed settings have two recordings each. Both count in prediction error, with their mean used for decisions.

* **Transfer** holds out MD-300 output 2 and five J288 setups.
* **Last** holds out MD-300 output 3 and one J288 validation setup with only two changed responses. Both reserves were filed together. Neither tests a new actuator family.
* **Move** starts from a designated calibration on the same output and changes the drawing and gains. It reuses 161 of the 179 targets. The greatest mean command difference in the held sets was 0.0351°. We use the source command without aligning against future measurements.

## Predicting angle

Mean absolute difference in degrees between predicted and measured angles over six seconds, averaged per setup then across setups. Lower is better. The final two columns use the [original BAM simulator and bundled parameters](https://github.com/Rhoban/bam/tree/1a5cd29e45f775d193af74af607fa363a11a8e5d). They may have used the test logs for calibration and have a different information budget.

| Split | Logs / setups | Scaled | Nominal | Fitted dry friction | Single fit | Ensemble | Transport | BAM M1 | BAM M6 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Transfer | 111 / 12 | 1.688 | 1.431 | 1.441 | 1.034 | 0.992 | **0.961** | 1.609 | 0.951 |
| Last | 68 / 9 | 1.079 | 0.958 | **0.784** | 0.839 | 0.824 | 0.818 | 0.913 | 0.545 |
| Transfer, move | 102 / 11 | 4.661 | **1.528** | 1.883 | 1.684 | 1.654 | 1.613 | 1.728 | 1.008 |
| Last, move | 59 / 8 | 2.312 | 1.032 | 1.071 | 0.990 | 0.968 | **0.961** | 0.913 | 0.583 |

Bold marks the lowest error among the matched methods. The correction improved on the ensemble by 0.031° on transfer (paired 95% interval 0.017 to 0.042°) and 0.006° on last (−0.005 to 0.014°). On transfer, transport scored 0.667° on MD-300 output 2 and 1.372° on J288. On last it scored 0.852° on MD-300 output 3 and 0.540° on J288. The 4,096 resamples preserve complete setups within each output. They cannot estimate variation across new motor families.

## Predicting a pass

A pass requires a mean absolute difference of at most 5° between the commanded angle and the measured angle. We calibrated tracking intervals and pass probabilities once on development. Coverage and width are for nominal 90% intervals. Brier score is the mean squared error of pass probabilities, compared with always predicting the development pass frequency.

| Split | False / predicted passes | Missed passes | Coverage | Width | Brier / frequency |
|---|---:|---:|---:|---:|---:|
| Transfer | 0 / 74 | 0 | 94.6% | 4.67° | 0.006 / 0.229 |
| Last | 2 / 58 | 1 | 95.6% | 3.62° | 0.042 / 0.201 |
| Transfer, move | 6 / 71 | 0 | 100% | 7.12° | 0.052 / 0.239 |
| Last, move | 5 / 53 | 0 | 100% | 5.43° | 0.065 / 0.223 |

**Two confident mistakes**

On `MD3-150-0257`, `up_and_down` at P 120 and derivative gain (D) 400, the forecast gave a 94% pass probability and 3.81° tracking error. The measured error was 6.09°, beyond the 5.15° upper limit. On `MD3-150-0238` at the same settings, it gave 5% and the measured error was 4.35°. A threshold can reverse the recommendation even when the sign of change is correct.

## Choosing a change

Among 62 same-setup decisions, five offered only one candidate. Transport and highest P (lower D on ties) selected the same option 61 times. **Both recovered 28 of 44 initial misses**, every case with a successful recorded change. Both retained all 18 initial passes. Mean excess error over the best tested setting was 0.173° versus 0.176° on transfer and 0.031° for both on last.

The one disagreement was `J288-150-0316` on `sin_sin`. Transport selected the higher D and measured error fell from 15.38° to 9.93° versus 10.04° for lower D. Both missed the primary target. This choice mattered at 10°. Across the two reserves, transport versus highest P recovered 19 versus 19 at 2° and 12 versus 11 at 10°.

When stopping costs 5° and another low-gain recording costs 0.1°, the decision rule purchased zero probes. It tied the no-probe policy at 3.122° and 2.618° average cost across the two splits, stopping 11 and four times. One stop missed the 4.35° success above. Always buying the first available probe cost 3.244° and 2.675°. Buying the most uncertain cost 3.244° and 2.718°. These costs summarize a choice among the recorded settings, including stops. The records establish no savings in physical build cost.

## Reproduce

From the repository root, check the ZIP, source hashes, assignments, per-record forecasts and setup means offline with the Python standard library.

```sh
python -m checks.joint.reproduce
```

For a fresh replay, use Python 3.12, NumPy and a C++17 compiler. The original run used NumPy 2.3.5. Choose a new folder. The first command downloads the pinned GitHub release assets, refits all forecasts and grades every row. The second rechecks local forecasts without downloading or refitting.

```sh
python -m checks.joint.reproduce --folder out/bam --download --refit --workers 4
python -m checks.joint.reproduce --folder out/bam
```

Default replay requires identical forecast array files. If another platform differs, `--allow-roundoff` reports how many array hashes changed and compares the filed summaries within 1.1 × 10⁻⁸ radians and published metrics within 2.1 × 10⁻⁶ in their reported units. Decisions and count checks still apply. This weaker mode cannot establish identical trajectories.

For the optional privileged comparison, install `colorama==0.4.6` and expose the unmodified BAM checkout only to this command.

```sh
git clone https://github.com/Rhoban/bam.git out/bam-source
git -C out/bam-source checkout --detach 1a5cd29e45f775d193af74af607fa363a11a8e5d
PYTHONPATH="$PWD/out/bam-source" python -m checks.joint.reproduce --folder out/bam --bam-out out/bam-reference
```
