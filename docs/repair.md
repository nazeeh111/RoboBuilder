# Repair a failed run

[Download the offline desk](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/repair/RepairDesk.zip) · [Wheel exchange](../builds/repair/Joint-K88.zip) · [Camera brake](../builds/repair/CameraBrake.zip) · [Study](../study/motion/README.md) · [Bench requirements](transfer.md)

Unzip **RepairDesk.zip**, open **index.html** in a current browser with H.264
support and choose **Deck 02**. No server, Python or API key is needed. The
recordings, analysis, parts viewer and downloads all work offline. None of
these files operates hardware.

| What you have | Open | What the desk can return |
|---|---|---|
| A ramp drawing and parts on hand | [Choose a build](commission.md) | Identify the measurement that separates a build, another program and a stop. |
| An unmarked wheel on B88, D112, SF104, P88 or P96 | [Wheel camera](wheel-camera.md) | Read the tyre crossing on a 352 mm landing and save the exact decision or the missing measurement. |
| A drawing of the ramp, or two similar candidates | [Check a ramp](../study/motion/SLOPE.md) | Narrow down the drawing and see which brake times passed on each. |
| A side view with two visible points and no marker | [Measure motion](#measure-a-run-without-a-marker) | Travel in screen pixels, tilt and a trace with explicit gaps |
| A red centre-of-mass marker and a supported starting program | [Repair a run](#bring-a-local-first-video) | An inspected timer or parts change, or what to check next |
| A dot between the wheel hubs on the 29-piece d2 drive | [Camera brake](#take-a-second-measurement-during-the-retry) inside Repair a run | A separate dry retry experiment |
| A dot between the wheel hubs on a raised 31-piece drive | [Time a retry](#time-a-retry-on-a-raised-drive) | A fixed timer, a request for a fresh view or a stop |

## Measure a run without a marker

![Two visible wheel hubs and their projected motion](figures/tracking.jpg)

1. In **Measure motion** choose **Load example** or a short side-view MP4.
   Select the rear and front hub centres or two fixed chassis features.
   Choose features that will stay in view. Avoid moving tyre treads,
   reflections and a repeating row of holes.
2. Use the magnifier, check the points and select **Track forward**.
   Inspect both overlays near the stall. The plot shows horizontal
   travel of the midpoint and angle of the line between the points,
   sampled at 12 Hz in a 480 × 270 image. Zoom, camera motion or
   perspective can change both readings.
3. If a feature disappears, move to a clear frame and mark the same
   pair again. Keep gaps in the record. **Save trace** stores the
   measurements and labels each manual anchor. It supplies no motor program.

![The second reader marks a candidate pair and points out disagreements](figures/pair-search.jpg)

Choose **Check this track** to run a second search from the same two
clicks. Blue diamonds mark its candidate pair. If either point differs
by more than four pixels, the desk groups nearby disagreements and
jumps to the largest one. **Next check** visits the remaining sections,
including gaps. **Save trace** keeps the separate findings in
`search_check`. Check a stationary reference in the background if
the camera moved.

On [12 more historical clips](../study/motion/LOCATE.md), the second
search found 44 of 57 readable pairs against 34 originally. It also
gave five wrong answers against one. Keep a gap if you cannot decide
which feature you are looking at.

On four [published physical views](../study/motion/UNMARKED.md) the
automatic pass recovered both landmarks at only 4 of 10 readable checks.
Treat a smooth trace as something to inspect. An incorrect correspondence
can still look smooth. These two-point traces alone cannot justify
a repair.

![Checking a pair of landmarks from a second anchor without erasing the forward measurement](figures/backward.jpg)

For a second opinion, mark the same two features on a later clear
frame. Select **Check backward**. The desk keeps the original trace
and stores this review separately. In [eight more gallery views](../study/motion/RETURN.md),
using both anchors recovered five correct readings and added three
wrong ones. Inspect the two overlays at their largest disagreement.
The backward pass sees the future and cannot drive a live brake.

For an unmarked approach to a 352 mm landing, the [wheel reader](wheel-camera.md)
asks a smaller question. When does the tyre reach a specified line?
It can use the pixels of a partial view without claiming that it
recovered the full trajectory.

## Watch a brake arrive too late

Download [the study](../builds/repair/MotionStudy.zip) and open
**Approach.html**. Scrub the two restarts together. Choose **A loose
joint** to see the front connection fail even after advancing the brake.
Choose **One stud forward** for the same disturbance on a shifted
drive. The earlier program is a simulation experiment.

The [V88 and V96 kits](../study/motion/APPROACH.md) run from the
command line. They return a screened schedule when the observation
allows one. An arrival by frame 18 triggers a stop. Record launch
and motor response on the same clock, inspect the front spacers and
check the landing measurement. Do not move the motor based on a
crossing alone.

## One frame hides two different failures

![Repair desk with the two tracks overlaid at frame 15 and the failed stopping check](figures/repair.jpg)

Both simulations use the same 29 pieces, the same two L motors at level 6,
the same 25 mm gap and the same 3.05 s brake. The red **centre of mass**
marker first reaches 200 mm at frame 15. That means 1.875 s after GO.
The thin grey tick marks the original brake. Leave the overlay on. Select
**Peak** and **Last sample** to see where the tracks separate.

| First film | Peak | Position at 6 s | Checked menu only | Independent stop review |
|---|---:|---:|---|---|
| Deck 02, repeat 283 | 480 mm at 3.250 s | 480 mm | Exchange both rails. One candidate held in the short-deck replay. | Keep it unpowered. The longer robot held in 4 of 5 stock tests. |
| Deck 07, repeat 283 | 425 mm at 3.125 s | 380 mm | Stop. None of the other checked programs held in that replay. | Keep the parts. Check grip and unloaded motor speed separately. |

Choose **Checked menu only** to reproduce the original design choice. The
Deck 02 proposal returns two 32018 beams and calls for two 3703 beams.
It reuses the other 27 pieces. With power isolated, move the axle centres
from ±48 to ±56 mm and the motor centres from ±32 to ±40 mm. Keep the gap
and level. The proposed brake moves to 3.15 s. **View the steps** shows
the teardown, hole numbers and reassembly. A failed independent hold takes
precedence over the proposal. Use **Inspect proposal** for a rejected change.

Under **Timing first**, the desk also screens new motor schedules. For these
two runs the proposed 3.50 and 3.85 s timers both held in the reduced
short-deck simulations. They earned crossing credit in all five separate
full-model stock runs each. They held in just **one and zero**. For both,
nominal support was lost at 3.49 s, before the delivered brake. **Reject
both timers for a powered trial.** A rejected comparison can be saved for
inspection. A decision with no candidate contains no target file.

## Check whether to touch the hardware

Choose **Seam**. Select **Go to closest sample** in the underbody view.
A negative number is predicted overlap between the placed part and the
measured obstacle. Each side shows its own worst point. Confirm contact
with an unpowered fit check. Flex, tyre deformation, angle, loose joints
and wheel slip can all change the interpretation.

![Placed part sections before and after a wheel swap on the Seam example](figures/clearance.jpg)

Try **Joint** for a case with [complete dry files](../builds/repair/Joint-K88.zip).
Open `CHANGE.md` in the extracted folder, then `after/viewer.html`. The
estimated interference near the front motor changes from −10.71 mm to
+1.08 mm. That margin is small. Check it before spending parts.

1. Disconnect power. Support the two rails. Leave the long axles centred at
   Y = −8 mm and keep the gears, leads and receiver in place.
2. Return all four 56145c01 wheels. Pick four 32020c01 complete wheels.
   Keep the other 27 pieces. No printing is needed.
3. Fit the right wheels at Y = −56 mm and reverse the left pair at
   Y = +38.5 mm. Verify a 9.72 mm rise, frame squareness, shaft play,
   tooth mesh and a full free turn.
4. Check the proposed program on paper. Keep level 7 and the 25 mm gap.
   The brake changes from 3.75 to 2.62 s. Use `python3 after/control.py
   --dry-run`. This program passed the separate three-run Ramp 1 crossing
   check. A five-second full-model stop on that reference and any physical
   result remain unverified.

If a simulated solid box appears to snag, compare the actual underside
height in **Why this change?** with the proposed contact point. In one
study 53 first failures disappeared when the model used individual parts.
Count that as a reason to inspect the model. The robot had not changed.

## Take a second measurement during the retry

In either deck example choose **Try a camera brake on the simulated retry**,
then **To decision**. The controller consumes frames one by one. It cannot
see how the retry ends. Drag the shared clock at **Watch the stop** to
compare the long timer with a camera trigger in the full simulator.

![Two synchronized stock Ramp 1 renderings showing the late timer and the camera brake](figures/stop.jpg)

This experiment uses a **different marker**. Measure halfway between the two
camera-side wheel hub origins, along the axle span. On the d2 robot the
first sample at or beyond 470 mm triggers a brake after a 125 ms processing
allowance. Round up to a 50 ms slot, earliest 2.85 s. A missed line by
3.875 s gives a 4.05 s deadline and an unsuccessful measurement. A missing,
ambiguous or implausible marker stops the preview. A timeout must never be
read as a recommendation.

The two short-deck retries selected 3.25 and 3.50 s. These are **outputs
for those retries**, never presets. Only the geometry, program and rule
carry over. A new side view is needed on the new run.

The [portable camera kit](../builds/repair/CameraBrake.zip) includes all
12 reachable schedules, the 29-piece pick list, insertion paths, assembly,
controller and tests. With Python 3.12, from inside its extracted directory,
try these completely offline previews.

```sh
python3 control.py --example deck02
python3 control.py --example deck07
python3 control.py --example timeout
```

## Time a retry on a raised drive

Choose **Time a retry**. The **Late arrival** example misses the line
on the first run. The fitted rule asks for one more measurement.
**Reveal the retry** shows when the new run reached the line.
**Marker lost** shows when the system refuses to choose a time.

Try **Changed pace** next. Leave **Ask selectively** on, then switch
to **Watch every retry**. On this restart the first film reaches the
line at frame 21. The retry reaches it at frame 27. Compare **Timer
fires**, **Retry signal**, **New brake** and **Hold check**. The first
2.75 s choice stops short. At 3.50 s the very same simulated robot holds.
All times here are measured from GO. None is a reusable preset.

![Two corresponding retries with a shared playhead](figures/retry.jpg)

For local files choose **My recording**. Check your machine against
[the kit](../builds/repair/Restart.zip). The supported starting programs
are **G104, E104 and T112**, each with 31 pieces, 25 mm gap, level 6
and a 3.05 s brake. Use a red marker halfway between the visible hub
centres. Measure from the panel foot to the start of the level landing
horizontally. The supported range is 375–440 mm with a 352 mm landing.
Calibrate each separate recording at GO. The reader looks for the
first sample at the measured distance plus half the axle span plus
16 mm, rounded to 5 mm. It allows 125 ms to respond.

Save the timing kit to compare all three frames. Open `frames/G104/ASSEMBLY.md`
and check `inventory.csv`, the initial `3050/design.json` and the wiring.
Inside the extracted kit try these commands with Python 3.12.

```sh
python3 control.py --example early
python3 control.py --example measure
python3 control.py --example measure --show-retry
python3 control.py --example lost
```

A saved decision is for one frame and its exact starting bytes. Use
the [checkout example](reproduce.md#replay-two-camera-recordings) to
recreate the decision and verify it against the original recordings.
The [comparison](../study/motion/WINDOW.md) prices a fresh reading
separately. Cost assumptions can be changed under the videos.
The stock crossing check alone cannot certify a stop on the measured ramp.

## Bring a local first video

1. Choose **Use my video**. Use a fixed, perpendicular 16∶9 side view, a
   single distinct red centre-of-mass marker and a ruler in the same plane.
   Keep the full motion from GO through at least 6.125 s after GO for
   49 complete samples. Use an uncut MP4 of at most 60 s. Exclude other
   saturated red objects. Do not use the hub marker here.
2. Set GO. Enter a known horizontal distance, select **Mark two positions**,
   and click the obstacle origin and then a point that distance downstream.
   Either travel direction works. The scale is 100–400 pixels per metre
   after resizing to 320 × 180. Each step is 125 ms, each position bin 5 mm.
   The desk also tests what a ±5 mm origin shift would change.
3. Supply the exact starting `design.json` or choose its matching program.
   Confirm the gap and layout. A matching filename alone proves nothing.
   Reformatting a design changes its byte identity. Unrecognized machines
   need [a new qualification](design.md) before this library can issue a change.
4. Enter the measured drawing and choose **Analyze video**. Check
   **Calibration**, then **Check my inventory**. Enter totals including
   installed pieces. Zero unavailable parts. A missing start, an ambiguous
   marker, an unavailable change or a missing exact reference pass can
   all block a recommendation. Recheck the cause indicated by the desk.
5. Save the ZIP. It contains the setup, selected stock, measured track,
   diagnostics and instructions, plus the revised design and program
   when present. The original MP4 stays on your computer. Keep it for
   audit. A local file never becomes a verified physical success.

| Family of starting files | Supported obstacle input |
|---|---|
| Ridge paired drive | Reference ramp profile and landing length |
| F104, R104, M112 | Terrace, Hollow or Ribs |
| SF104, SR104 small-wheel starts | Crown, Sill or Bench with a measured dimension |
| L80, L88, K88, K96 | Seam, Bridge, Trough or a custom side elevation |

All lengths are millimetres. A custom drawing starts at `[0,0]`. Use 2–40
points ordered by horizontal position with at least 1 mm spacing. End at
X = 150–750 and give a level landing of 240–352. Heights are −100 to 240
and the absolute slope cannot exceed 1.2. Up to 20 rounded thresholds
can be specified by centre X and radius in (0, 25]. The
[example setup](../examples/joint-camera.json) describes the Joint film.
The drawing is a 2D section. It cannot describe a chasm, overhang, skewed
step or deformable surface.

## Reproduce or apply a change from a checkout

Use the [Python setup](../README.md#rebuild-and-replay). Run each command
at the repository root with a fresh destination. Only the desk archive
and standalone player avoid the checkout dependencies.

```sh
python -m forge repair --case deck02/283 --mode motion --out out/rails
python -m forge repair --case deck07/283 --mode motion --out out/stop
python -m forge repair --case joint/00/283/K88 --out out/joint
python -m forge check-repair out/joint
python -m forge apply-repair out/joint out/joint/before.json --out out/next.json
cmp out/next.json out/joint/after/design.json
python -m forge verify out/joint/after
```

The default `--mode auto` prefers a qualified brake edit when available
before consulting the checked menu. `motion` uses the menu alone.
`retime` permits only a brake-time proposal on Ridge, F104, R104 and M112.
Any unsupported request must be reviewed before proceeding. The reference
check covers a stock course and exact submitted bytes. It cannot authorize a
custom obstacle. `diagnostics.json` is a separate review after selection.
An entry in `decision.json` is the underlying **proposal**. Read `CHANGE.md`
and the stop review before using any comparison file. The patch checks the
source digest and previous values. It writes a fresh file, never the original.

Replay the included left-going H.264 film through the local-video path.

```sh
python -m forge repair --video out/joint/first-SIM.mp4 \
  --setup examples/joint-camera.json --design out/joint/before.json \
  --out out/import
python -m forge check-repair out/import --video out/joint/first-SIM.mp4
cmp out/import/after/design.json out/joint/after/design.json
```

Substitute your own MP4 and setup. Use `--inventory counts.json` for
a mapping of part IDs to total counts. Missing IDs mean zero. With
`--design` the setup may omit `first`. Otherwise include the exact menu
key as in [the ramp template](../examples/repair.json). A false `failed`
flag prevents issuing a change. A film cannot certify a complete stop.

For the separate d2 **hub marker** preview use the following example.

```sh
python -m forge brake --video study/motion/nominal-SIM.mp4 \
  --setup examples/axle-camera.json --out out/observed
python -m forge check-brake out/observed
```

The sample clip is synthetic. The recorded design, marker, calibration
and latency assumption are required inputs. No rule here supplies a
hardware interlock or permission for a trial.
