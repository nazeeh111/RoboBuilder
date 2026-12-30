# Can two more clicks recover a lost unmarked track?

The [existing tracker](UNMARKED.md) was accurate on a subset of point
pairs. It returned both visible points at only four of ten readable
physical checkpoints. A user with a completed recording can often see
the landmarks again at the other end of an uncertain patch. A second
anchor is legitimate evidence for a retrospective measurement. It cannot
be used by a causal brake on the same run.

## Question and budget

Given a fixed side view at 480 × 270 and 12 Hz, keep a single initial
pair of clicks and compare the original forward tracker against a new
forward reader. Can the reader salvage more accurate positions without
inventing a track? Then allow the same second pair of clicks to both
methods. Track backwards from the last image in addition to tracking
forward. Retain both independent recovery reports. Keep gaps at large
disagreements or missing positions. Never use a future point to train,
smooth or interpolate a path. Compare the extra manual cost separately.

Measure point error in pixels, projected angle error in degrees and
coverage. The primary count is interior checkpoints where **both**
points are within 5 pixels of their respective references. Also report
unanswered checkpoints, any answer with an error greater than 5 pixels,
errors conditional on a returned pair and the count of completely
accurate clips. Keep the same interior denominator across methods. No
credit for an anchor. Use a paired resample of whole cases, 4,096 draws.
Do not combine physical and simulated evidence.

## Reserve before implementation

* Render both raised G104 and J96 drives with the 3.05 s brake as
  unmarked machines, at nominal 21°, 23.5°, 27.5° and 31.5°. Hold back
  all eight combinations and three draws each. The drives have appeared
  elsewhere, but these are fresh unmarked views and settings. Use
  `shuffled(3, "return-v1/" + str(angle_in_tenths), ...)` with the
  power, delay and sideways bounds in [the first study](TRACK_PLAN.md).
  Mirror odd draws. The default MuJoCo side view and recording endpoint
  of the first study apply. Retain exits, insufficient contrast and
  incomplete tracks. Supply exactly the two projected points in the
  first image and, if allowed, the final image. Hide every interior
  reference from the image process. Keep both drives together when
  resampling settings within a slope.
* Reserve the following eight unchanged physical gallery recordings
  for the reader. Use all of them even if the view or mechanism is
  unsuitable. They cover four configurations. Past crossing outcomes
  and earlier gross motion summaries may already be public. Do not
  claim unseen physical builds or new trial results.

| Course | Pinned gallery filenames without extension |
|---|---|
| Gap 1 | gap-l1-astra, gap-l1-sol |
| Gap drop 2 | gapdrop-l2-sonnet, gapdrop-l2-opus |
| Wall 1 | wall-l1-sonnet, wall-l1-sol |
| Bridge 3 | bridge-l3-astra, bridge-l3-opus |

Inspect the first 3 s at half-second intervals. If shorter, end on the
last sampled image within 3 s. Use a consistent rear and front point,
or a consistent left and right detail on the same rigid part. Declare
unreadable checks and keep their count. Record the selected points
before estimating any hidden positions. When there is no visible
start, retain missing answers. When a final pair is unavailable, keep
the one-way result for that case. Report coverage among all interior
checkpoints as well as the visible subset. Resample the physical pairs
of views by course. These are approximate single-reviewer estimates
with no independent hardware pose reference. Crossing labels, design
files, simulator settings and case identities never enter the reader.

Use only the original four development clips in `unmarked.py` and
synthetic controls during implementation. Keep the old and new
methods and both budgets in the report, even if a simpler one wins.
Do not tune on any new test recording or on the previous reserved pairs.
Only original simulation renders and numeric measurements may ship.
Never treat a recovered trace as a motor command or physical rescue.
