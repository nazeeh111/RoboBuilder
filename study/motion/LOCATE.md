# Check the track before changing a part

[Open the offline desk](../../builds/repair/RepairDesk.zip) · [Instructions](../../docs/repair.md#measure-a-run-without-a-marker) · [Plan](LOCATE_PLAN.md)

![Two estimates of the same pair, with disagreement and gaps available for review](../../docs/figures/pair-search.jpg)

In **Measure motion**, select two features on the chassis, **Track
forward** and **Check this track**. Both readers start at the same two
clicks. The second searches for a plausible pair together. It may
recover after a miss. The desk keeps the original reading, the proposed
pair and any gaps separately. Inspect the largest disagreement, then
use **Next check**. With repetitive axles a wrong match can look steady.

Neither forward reader sees future images or knows which trial, obstacle,
program or outcome is on screen. A [backward review](RETURN.md) gets a
later annotation and answers a different question. No part of this
measurement issues a motor schedule.

## Published footage

We reserved six configurations with two existing videos each for this
comparison. We knew the published task outcomes. After freezing both
readers, one reviewer marked the visible pair every sixth frame plus
the final frame, up to 37 frames at 12 Hz. See the [annotations and
visibility notes](locate-annotations.json). The initial click is free
for both readers. Score later checkpoints on a 480 × 270 image. **Both**
ordered points must land within five pixels of the reference.

| Reader | Correct / visible | Wrong | No answer | Answer on 14 unclear images | All visible checks correct |
|---|---:|---:|---:|---:|---:|
| Original | 34 / 57 | 1 | 22 | 0 | 3 / 12 clips |
| Pair search | 44 / 57 | 5 | 8 | 3 | 7 / 12 clips |

The second reader gained 11 correct pairs and lost one. The estimated
gain was 17.5 percentage points, with a descriptive 95% interval from
0 to 34.4. All five wrong pairs came from Bridge 2. The 95th percentile
error among answered visible points rose from 2.57 to 5.95 pixels.
**Use it as a second opinion.** Filling every gap with an estimate would
hide real errors, especially when the viewpoint shifts.

At three pixels the counts were 33 and 41. At eight they were 34 and 48.
A later check restricted to 46 pairs that moved more than five pixels
from the start gave 23 and 33. That restriction was chosen after
annotation. There is no independent second manual reading.

[Per-check results](locate-gallery.csv) · [Summary by video](locate-gallery-results.json) · [Coordinates](locate-gallery.json)

## Separate simulation

V88 and V96 shared 16 new settings, four each at 19.1°, 23.4°, 28.7°
and 33.4°. Both layouts were familiar. We hid the later projected
points from both readers. Two of the 32 clips ended early. We retained
all 1,521 visible post-anchor checks. No solver failed.

| Reader | Correct | Wrong | Missed | All visible checks correct | Median / 95th percentile point error |
|---|---:|---:|---:|---:|---:|
| Original | 1,291 | 1 | 229 | 14 / 32 clips | 0.69 / 2.06 px |
| Pair search | 1,356 | 0 | 165 | 16 / 32 clips | 1.12 / 2.67 px |

The gain was 4.27 points with a 95% interval from 2.59 to 6.12.
We drew 4,096 paired resamples in each domain, keeping each historical
configuration together and both simulated layouts together within
slope. The intervals omit annotation uncertainty. The simulation
missed the costliest failure in the physical images, a plausible but
incorrect identification. Neither test measures robot task success.

[Per-frame results](locate-sim.csv) · [Summary by clip](locate-sim-results.json) · [Projected points and readings](locate-sim.json)

## Recheck

Run from the [full checkout](REPLAY.md). The first two commands exercise
the synthetic controls and regenerate both result tables. The optional
last two use the pinned gallery checkout from [the replay](../../docs/reproduce.md)
to decode the physical clips locally. The source films remain with their authors.

```sh
node checks/motion/locate_controls.cjs
python -m checks.motion.locate_report --out out/Tracking
python -m checks.motion.locate_test --gallery "$GALLERY" --out out/new-track.json
python -c "import json; assert json.load(open('out/new-track.json')) == json.load(open('study/motion/locate-gallery.json'))"
```
