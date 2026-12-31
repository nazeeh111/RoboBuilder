# Can a bare camera replace the red dot?

The previous [clock stress test](CLOCK.md) used a simulated red point
at the midpoint of the two near wheel centres. That point requires
a known physical location, visibility throughout the run and a new
attachment. A two-point tracker on unmarked video also lost long
sections. The timing decision only needs to know **when the front
wheel reaches one place**. Can we identify that event from a change
in the image of the landing, without tracking the whole chassis?

Before any new trajectories, freeze the following reservation. No
physical machine will be run. Public historical clips are separate
image checks with known earlier task outcomes. This is a prospective
experiment within the simulated environment, conditional on the
matched sensors and the model. Keep prior approvals untouched.

## Information and limits

Use a fixed perpendicular side camera. Indicate the start and end of
a 352 mm horizontal landing in the plane of the near tyre. Both views
and both marks are available before GO. The wheelbase and tyre radius
are public geometry. Sample 8 RGB frames per second. One frame of
processing allowance is mandatory. Do not estimate hidden template
motion from wheel poses. The unmarked reader receives only RGB
observations or grayscale samples derived from them and these public
settings. It may learn the empty landing from its first frame. It must
stop reading on a decision. Never provide the case name, simulation
parameters, joint positions, outcome, time of goal, power, future
pixels or simulator state to the optical policy.

The red comparison uses the established rendered dot on a separate
view of the same state, the wheel span, crest and calibration. That
view is never provided to the bare-camera reader. Both cameras use
the same optics, mirroring and calibration disturbance. A camera is
charged once per policy per retry, independently of diagnostic capture.
Start both drives at level 6 from 25 mm, with a 3.05 s initial brake.
Use the [eleven clock times](SLOPE_PLAN.md) plus 3.50, 3.65, 3.75,
3.90 and 4.00 s to cover slower drives. No stock or drawing admission
in this comparison. Take the earliest available time at least one
frame after a trigger. Invalid input, no trigger by 3.875 s or a
missed slot gets no credited action. A 4.05 s simulation deadline is
never issued as a recommendation. Use current official part and
wiring checks for all designs, plus insertion screening of both
starting layouts. A custom trial cannot approve a program on stock.

## Reserve before implementing the new sensor

The only mechanical screening so far has been static. Use the new
31-piece **B88**, with L drives on 16-stud rails at front X = 48 mm
and rear X = −40 mm, and the 31-piece **D112**, with symmetric M
drives at ±56 mm on 16-stud rails and large tyres. Both have radius
31.32 mm. They are related to prior drives, with different geometry.
An alternate D96 was excluded before simulation because the left
bush insertion was blocked. Keep the two selected drives even if one
is unable to complete the task.

Take nominal slopes **19.5, 21.5, 23.8, 25.5, 28.5 and 32.5 degrees**
from the stock hinged panel generator and rubber mat. Test six new
settings per slope shared across these two frames, giving 72 starts.
Use `shuffled` with the seed `bare-side-v1/` plus the nominal angle
in tenths of a degree. Use the [stress test](CLOCK_PLAN.md) five
pairs of first/retry columns for drive, command delay, lateral offset,
origin and scale. Add three pairs for vertical pixel shift [−1.5, 1.5],
camera distance [1.13, 1.40] m and vertical field of view [37, 45]°.
Mirror odd settings. Project the two marks on the near hub plane
with these optics and perturb their calibration. Both positions are
perturbed consistently with the camera origin and scale. The camera
remains fixed after GO. No shake, zoom, shadows cast by operators,
lens distortion, occlusion or physical colour distribution is promised.

For development use only the earlier J96 and G104 layouts at nominal
22° and 30°, simple synthetic negative controls and the previously
viewed Astra Ramp 1 recording. Retain all reserved cases. No policy
tuning on the new layouts, settings or held-out physical films.
Commit the reader, action rule, test draws and first acquisition
harness before collecting the new observations. Save every initial
result and chosen intervention before evaluating the alternatives.

## Matched alternatives and endpoints

For each failed first run, allow one retry on the same robot with
identical underlying restart conditions across arms. Count successful
starts once. No new model call or part purchase. Compare five conditions.

* Repeat 3.05 s.
* Adjacent timer. Choose 2.75 s if the unmarked first film reached
  the line by 3.05 s. Choose 3.35 s on later arrival or timeout.
  Withhold the action for an invalid view.
* First-film clock. Use the command derived from the first
  unmarked recording, if timely. Otherwise withhold the action.
* Detect the same event again during the restart, with no marker.
* Trigger the same clock using the original axle-midpoint red marker
  on the restart. The comparison accounts for the information supplied
  by a fiducial. No observed price for mounting a marker is available.

Compare the live unmarked trigger against the first-film clock as the
primary contrast. Compare with the marked trigger and repeat separately.
Use the [five-second 100 Hz hold](HOLD_PLAN.md). Retain solver errors,
dropped detections, late actions, unscored crossings and all misses.
Check decisions against the pre-brake inputs. Store decision prefixes,
every sample used by the detector where practical, and all four
wheel positions over the hold window at 100 Hz when a goal is reached.
Keep the human-readable ledger separate from any large numerical
witness files. Use the same cost assumptions and 4,096 paired setting
resamples within slope as [before](CLOCK.md). Report clips with missed
and mistimed optical detections. Describe the range of raw individual
effects as well as averages. Never pool additional footage with this
comparison. The target is useful simulated performance with no added
builds. This study has no equivalence margin.

## Separate check on historical films

Reserve all three remaining Ramp 1 views, `ramp-l1-opus`,
`ramp-l1-sol` and `ramp-l1-sonnet` in the pinned public gallery.
These outcomes may already be known. The question is only whether
a front-wheel passage is visible. Before running the new detector,
record the interpreted line and the first visible wheel or leading
rigid drive crossing on these videos by eye at 8 Hz, in the fixed
side view. Record a range if ambiguous and retain no-event clips.
Do not turn a blurred or hidden crossing into a precise time.
The developmental Astra view is excluded. Account for causal input
and the 32-sample decision horizon. Keep missing observations visible,
and label any assisted calibration. Goal crossing, lateral safety and
the result of a different motor program cannot be inferred from these
checks. No real footage, crops or audio may be published.
