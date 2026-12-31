# Look back from the last clear view

A second pair of clicks can find an earlier position that the original
forward pass missed. It can also introduce convincing errors. **Keep
the two traces separate for review.** Never use either unmarked trace
as a brake trigger.

[Plan](RETURN_PLAN.md) · [Original tracker](UNMARKED.md) · [Frozen comparison](../../forge/viewer/repair/return.js) · [Manual readings](return-annotations.json)

## What was measured

At 12 Hz in a 480 × 270 side view, an operator identifies two fixed
details. The forward pass compares grayscale patches. The experimental
recovery tries a short step using brightness and edges, then checks the
reverse correspondence and span. Up to four restarts are possible.
The separate two-anchor experiment adds another marked pair on the last
frame where the protocol calls for one. A second tracker runs backward
through actual pixels. If both directions return positions and either
endpoint differs by more than four pixels the combined evaluator leaves a
gap. Otherwise it takes the match closer to its starting anchor. This
rule is for evaluating completed recordings. It has access to later
evidence and is unavailable during the original attempt.

All methods are judged on the **same interior frames**. An answer
counts as correct only when each point is within five pixels of its own
reference. A wrong pair has at least one larger error. Gaps count
against coverage. The two anchor frames never earn credit. The error
statistics below apply only where positions were returned.

## Simulated images

The [24 fresh unmarked sequences](return-sim.json) use G104 and J96
under new conditions and four slopes, three paired settings per
slope. Give the reader only the authorized projected endpoints and
pixels. Keep interior projected positions with the scorer. One sequence
ended at the image boundary. No solver diverged.

| Reader | Correct / 1,120 | Wrong | Missing | All interior pairs correct, clips / 24 | Median point error | 95th percentile |
|---|---:|---:|---:|---:|---:|---:|
| Original, forward | 898 | 41 | 181 | 8 | 0.673 px | 3.015 px |
| Experimental, forward | 911 | 42 | 167 | 9 | 0.687 px | 3.032 px |
| Original, two anchors | 954 | 11 | 155 | 5 | 0.497 px | 1.940 px |
| Experimental, two anchors | 953 | 11 | 156 | 5 | 0.497 px | 1.941 px |

The original two-anchor method recovered 56 more correct positions
and made 30 fewer errors. It also returned fewer complete clips.
The gain was +5.00 percentage points, paired 95% interval
[−0.63, +10.28]. On 449 interior frames both directions agreed within
four pixels. All 449 passed the five-pixel test in simulation. None of
the visible physical checkpoints below had this agreement, so the
reliability of this signal on real hardware remains unknown.

[All simulated pairs](return-sim.csv) · [Errors, angles and intervals](return-sim-results.json)

## Published physical footage

The [eight film measurements](return-gallery.json) cover four newly
reserved configurations for this tracker. The crossing outcomes were
already public. I visually marked the first and final images and five
interior checkpoints per film, before running either reader. Two of
40 interior checks were unreadable. The final pair was identifiable on
five of eight clips. The remaining three kept their one-way result.
Manual readings are approximate and come from a single reviewer. They
provide no metric ground truth.

| Reader | Correct / 38 visible | Wrong | Missing | Complete clips / 8 | Median point error | 95th percentile |
|---|---:|---:|---:|---:|---:|---:|
| Original, forward | 11 | 1 | 26 | 0 | 1.002 px | 2.858 px |
| Experimental, forward | 11 | 2 | 25 | 0 | 1.024 px | 7.127 px |
| Original, two anchors | 16 | 4 | 18 | 1 | 1.024 px | 11.595 px |
| Experimental, two anchors | 17 | 5 | 16 | 1 | 1.050 px | 10.951 px |

The original second pass recovered five correct checks, all in the
two Gap Drop 2 films. It added three incorrect checks, including two
on the Wall 1 walking mechanism. The largest endpoint discrepancy was
**21.10 pixels**. The overall change was +13.16 percentage points
[0, +38.46]. This small spot check supports showing candidate matches
for inspection. It does not establish general accuracy or justify
automatic repair of the track. The experimental forward tracker had
one more wrong pair at the same count of correct positions. Keep the
original forward pass as the default.

[All physical checkpoints](return-gallery.csv) · [Errors, angles and intervals](return-gallery-results.json)

## Verify

Each interval uses 4,096 paired resamples. Keep both frames of a
simulated setting together within slope. For gallery views resample
the four configurations, each with two clips. The few groups and noisy
human estimates limit interpretation. Unreadable checkpoints and
unobserved surfaces prevent conclusions about physical braking or
hardware intervention. No clip has been redistributed.

```sh
node checks/motion/return_controls.cjs
python -m checks.motion.return_report --out out/return-report
python -m checks.motion.return_test --gallery out/gallery --out out/my-gallery.json
```

Use the pinned [local gallery checkout](../../docs/reproduce.md) and
the corresponding software decoder. The [simulation acquisition](https://github.com/nazeeh111/RoboBuilder/actions/runs/52858488801)
used the `return-views` stage on the pinned Linux stack. The physical
comparison binds the gallery hashes, sample times and inspection notes
before reading the estimates. A different FFmpeg scale or frame choice
can change the measurements.
