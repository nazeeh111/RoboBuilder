# Measure an existing unmarked failure without running the robot again

The red marker experiments do not imply that a phone recording of an
arbitrary chassis is a calibrated sensor. This separate instrument may
use a human to point out two persistent details in a fixed side view.
Return a trace with explicit gaps, or a request for a better view.
Never silently send a screen-space estimate to a motor controller.

## Development and exposure

The two published Steps level 1 failures were selected because the
earlier [historical comparison](../redesign/README.md) gave both a
low-motion diagnosis. The later replacement outcomes are known. The
gallery shows different mechanisms, a 103-piece Opus stair star and
Sol's cleated tractor. The calibration illustration called Opus Steps
also exists. The name is insufficient to identify a recording or
mechanism. Compare it with the gallery and with the released parts.
Do not assert that the project site's chosen film is the first numbered
trial. Check byte identity separately.

Use Steps L1 Opus and Sol, Ramp L1 Astra, and Rope L1 Sonnet as visible
development examples. Do not count them as held-out evidence. They
include pitch, unrelated camera scales, a low-motion failure, a tail
and rotating wheels. Only numeric annotations and measurements may
be released. No screen image, video or site code in a kit or log.

## Independent controls before tuning

1. Synthetic truth. Render two new drives under the full hinged ramp
   model with an unmarked side camera. Reserve all one-second segments,
   arm choices and camera poses of F104-3 and K88-large-4 at nominal
   slopes 25 and 29 degrees. Use 12 Hz, 480 by 270 images. Draw three
   settings per angle with the same `shuffled` routine, seed
   `unmarked-v1/A`, power multiplier [0.94,1.11], delay [0,0.095] s,
   lateral displacement [−0.001,0.001] m. Reflect odd settings. Supply
   the projected two facing hub centres in frame 0 only, then pixels.
   The evaluator may use the later projected poses. Stop evaluating a
   sequence at 4 s or the first time either hub comes within 12 pixels
   of the image border. Count all missing, invalid and lost estimates.
   Report coverage, endpoint pixel error, angle error and silent errors
   over 5 pixels separately. This is a measurement test only. No brake,
   contact, success or hardware credit. Do not refit on these traces.
2. Physical spot check. Keep Bridge L1 Astra, Bumps L2 Opus, Seesaw L1
   Sonnet and Steps L2 Sol as unmarked checks. These are published gallery
   clips with known outcomes, no independent metric poses and an earlier
   8 Hz image-difference analysis. Before running the tracker on any of
   them, mark a pair of visible details on their first frame and at up
   to three further times by inspection. Use anchors at 0, 1, 2 and 3 s
   or the last usable frame if shorter. Keep unknown landmark positions
   unknown. Report the absolute errors against those manual readings,
   the number lost and the reviewer dependence. Never treat a manual
   annotation as measured hardware ground truth. Do not tune on the
   check clips. Keep all four, including any untrackable attempt.
3. Negative controls. Include camera movement, an obscured landmark and
   a disappearing target in fixtures. An ambiguous patch should prompt
   inspection or re-anchoring. If a tracker can confidently follow the
   wrong part, show that failure. Never fill a gap with a predicted pose.

No new physical bench trial is permitted. The two tracked points define
a projected displacement and angle. Without another view, contact sensors
or a ruler in the marker plane these cannot identify force, slip, rear
clearance, wheel support or the effect of a proposed rebuild.
