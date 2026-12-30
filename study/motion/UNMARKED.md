# Can two clicks recover an unmarked run?

Select two features fixed on the same part of the robot. A pair provides
a motion estimate and a check on the apparent spacing. It can also reveal
pitch that a single marker would hide. The output is a screen-space
measurement for inspection. It never assigns a crossing or issues a motor
command.

[Plan](TRACK_PLAN.md) · [Frozen tracker](../../forge/viewer/repair/hubs.js) · [Simulated evidence](hub-sim.json) · [Physical film measurements](hub-gallery.json) · [Unmarked simulated sample](unmarked-SIM.mp4)

## First validate against projected part positions

Twelve simulated side views use F104-3 and K88-large-4, two slopes,
three settings per slope, 480 × 270 images at 12 Hz and no visible
fiducial. Odd settings are mirrored. Supply only the two visible hub
origins from the first frame. Withhold all later poses from the image
tracker. Compare against the projected hub origins until four seconds
or the first time a hub is within 12 pixels of an image boundary.
The controlled experiment used rendered RGB frames. The provided MP4
compresses one of them again and can yield a different stopping frame.

| Measure | Result |
|---|---:|
| Complete tracks | 5 of 12 |
| Positions with both points, excluding the two initial clicks | 494 of 568 frames |
| Missing pairs | 74 |
| Median point error on reported pairs | 0.649 px |
| 95th percentile | 2.372 px |
| Largest point error | 5.001 px |
| Points more than 5 px off | 1 of 988 |
| Median absolute angle error | 0.574° |
| 95th percentile angle error | 1.889° |

Errors condition on a point actually being reported. A tracker that
abstains frequently has fewer chances to make an observable error.
The seven early stops and the one unflagged error over 5 px are part
of the result. Neither precision nor coverage on these renders can
be assumed on real machines.

## Physical recordings, separately

We reserved four published gallery views before developing the method.
Their build outcomes were already known. At 0, 1, 2 and 3 seconds I
visually estimated the two facing hubs and recorded uncertain visibility
in [a separate file](hub-annotations.json) before running the tracker.
These are one reviewer's approximate positions. The first pair initializes
the tracker. There are 12 later checks, 10 with both landmarks visible.

| Gallery view | Visible checks after initialization | Both recovered |
|---|---:|---:|
| Bridge 1, Astra | 1 | 0 |
| Bumps 2, Opus | 3 | 0 |
| Seesaw 1, Sonnet | 3 | 3 |
| Steps 2, Sol | 3 | 1 |

Only **4 of 10** readable manually annotated pairs were recovered
without more clicks. The eight reported endpoints differed by a median
of 1.065 px, maximum 1.839 px. Six checks went unanswered. The other
two Bridge positions were not visually identifiable as the same pair.
No supervised correction is counted in these results. The videos have
no independent metric pose record. They cannot establish stopping
accuracy, successful intervention or physical transfer.

The two Steps 1 development films show why simple labels are insufficient.
The published Sol tractor has a 96 mm powered span with tyres and cleats.
The Opus star uses 144 mm spacing and spokes. The observed projected
rotation in their tracked prefixes is different. Both traces lose
registration before the end. This does not predict which of the
authors' separately designed replacements would work.

### Calibration audit

[The project page](https://github.com/ghadinehme/robobuilder.github.io/blob/ce606cd11281edab7dc90966fa21b02cc3a639a4/index.html#L238-L242)
shows a calibration example named Opus Steps L1. Its left panel shows
round wheels. [The benchmark submission](../../reference_results/designs/opus-5.5/steps_L1/cross.json)
has six-spoke stars with four sprockets. The pinned gallery's benchmark
movie shows those stars. The two videos have different file hashes and
different hardware in view. The released benchmark design exactly matches
its indexed submission bytes. None of its three numbered trial digests
appears in the early set. The shared task label is evidence of exposure
to that obstacle. It cannot establish use of this specific recording
or exclude other exposure. Preserve the [original overlap audit](../trials/README.md#prior-exposure).

## Reproduction

Use Node 22 or later, the checkout's Python setup, a local clone of the
[pinned gallery](https://github.com/ghadinehme/robobuilder.github.io/tree/ce606cd11281edab7dc90966fa21b02cc3a639a4)
and the project FFmpeg decoder. The tracker and the data checks do not
download or redistribute footage.

```sh
node checks/motion/track_controls.cjs
python -m checks.motion.hub_test --gallery out/gallery --out out/my-measurements
```

The synthetic negative controls cover camera translation, either point
hidden, a disappearing target and initialization on an empty image.
Recompute the [12 simulations](https://github.com/nazeeh111/RoboBuilder/actions/runs/52751866762)
on the pinned Linux stack with `MUJOCO_GL=glfw LIBGL_ALWAYS_SOFTWARE=1
xvfb-run -a python -m checks.motion.hub_test --out out/synthetic-check`.
FFmpeg resizing and browser seeking can change values near the
ambiguity boundary. Compare the decoded trace, tracker version, time
base and coverage together. Do not pool repaired traces with fully
automatic ones.
