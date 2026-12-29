# Does motion after a stall change what a builder should do?

**Status at reservation.** The two requested examples and the earlier
short-deck results are already public. Both first attempts used
`pair-96-8x24-d2` and the 8 Hz horizontal camera track first reached
200 mm at frame 15. Both were labelled short. One reached 96 px and
held. The other reached 85 px and drifted backwards. The released
short-deck data contain projected tracks from a 3D simulation, not
physical footage. Use these as diagnostic examples. Do not use their
outcomes, or any earlier short-deck outcomes, to fit or score a new
physical robot. Any additional analysis on that deck is retrospective.

## Prospective evaluation, reserved before fitting

Reserve all programs, combinations, attempts and camera data for these
three chassis. Only static checks of geometry, inventory and motor
compilation have been made. Prior stock ramp submissions and the original
96 and 112 mm paired drives may serve as development references.

* F104 uses two 16-stud rows. Move the entire front drive module of
  Ridge 96 forward by 8 mm, retaining the rear axle at −48 mm.
* R104 mirrors the change at the rear, with the front at +48 mm.
* M112 uses the smaller 43.2 mm wheels and M motors. Move both end
  modules of the 96 mm twin template outward by 8 mm, declare the three
  real rail studs at each saddle and move the outer shaft bushes inward
  0.25 mm. This is a different drive layout from the paired L motors.

The same nominal eligibility rules apply to every arm. For F104 and
R104 use the following pairs of drive level and brake time in seconds,
in order. (7, 2.39), (7, 2.60), (7, 2.88), (6, 3.10), (6, 3.35).
For M112 use (7, 3.12), (7, 3.35), (7, 3.66), (6, 4.05), (6, 4.35).
Use a 25 mm gap, stock inventory, common 40-piece and 400 g limits and
a terminal brake. For each submitted file check the original ramp 1
validator and unmodified three-run simulator. This reference qualification
is separate from the new tests. Retain all failed checks. Only programs
with complete passes can enter the candidate list. Include every chassis
that admits at least two choices, disclose any missing chassis and do
not claim that a reference ramp pass certifies a custom course.

Reserve all settings of three new obstacle shapes for evaluation.
All coordinates are in mm along travel, with an approach at height zero.

* Terrace has a rise from (0, 0) to (170, 78), a 70 mm flat shelf,
  then a second incline to (420, 170).
* Hollow descends to (130, −55), stays level to X = 235 and
  climbs back to (460, 0).
* Ribs has a level base, three transverse round ridges centred on
  X = 95, 230 and 345, with radii 7, 11 and 8 mm at floor level.
  Landing starts at X = 440.

For each profile draw sixteen stratified settings in Python with a
separate `random.Random("bb3/motion/" + profile)`, using lower-case
`terrace`, `hollow` and `ribs`. Draw each column in increasing stratum
order with `(i + rng.random()) / 16` and shuffle the column before drawing
the next. In order vary grip over 0.56 to 1.04, drive scale over 0.72 to
1.18, delay over 0 to 120 ms, drag over 0.018 to 0.062 and deck length
over 260 to 350 mm. Keep the deck length as known task geometry. The
other four values stay hidden. Use the same setting on all three chassis
and three repeats (117, 283 and 419). Randomize start, lateral offset
and yaw within ±5 mm, ±8 mm and ±3 degrees using a new local stream per
profile, setting and repeat. Preserve each realization on every retry.
Cycle the first accepted programs by (setting index + repeat index) modulo
the number accepted. This yields up to 432 assignments in 48 settings.
Use the same initial hardware, proposal and measured video in each arm.

The judge is a separate free-body MuJoCo stress simulation, with the
published part masses, wheels, centre of mass and placement. Use a
1 ms integration step and 25 ms scoring stride. Require the rear to be
10 mm beyond the start of the deck and the vehicle to remain upright
and supported, on the board and behind the end for five seconds.
Record failures, unknowns, and first successes. Recheck the first
repeat in each setting at half step. Keep the primary results if they
disagree and report sensitivity. No physical robot or physical score.

## Information and decisions

The controller may use the builder's original design, commands, inventory,
nominal obstacle drawing, camera calibration and the first failed run.
Only decoded marker motion may provide evidence about hidden conditions.
Do not give it a filename, case index, seed, true reason, grip, speed,
height, solver telemetry or outcome table. Use a fixed observation
horizon for stall evidence. Keep the first attempt and remaining budget
identical within each comparison. Test an anonymous isolated replay,
a change to unobserved outcomes, invalid or missing motion, and camera
error. No changes to the published physical or earlier virtual results.

Compare an unguided retry, a direct short or long video correction,
a controller using coarse timing without the full track, a motion
controller before seeing post-stall movement, and the full motion rule.
Use the same deterministic compiler and eligible menu for all. These
are ablations of the repair decision without additional language model
calls. No arm may use a second video, a purchased reading or a third
attempt. Save the controller revision before new trials and the
decisions before generating held-out alternative outcomes. Score all
eligible tasks, including abstentions. Do not tune on any of these results.

Primary contrasts are full motion versus direct repair and versus
coarse timing. Count successful rescues among failed starts and distinct
unsuccessful chassis over all assignments. A patch reuses the chassis.
A new chassis after a failed start costs one replacement even if it
succeeds. Also report total successes, simulated false passes, attempts,
stops, actual replacements, cost per success and paired intervals with
4,096 bootstrap resamples of whole settings, keeping all chassis and
repeats together. Report by obstacle and chassis. Use 0.8 units per
assembled chassis and 0.2 per attempt. Do not claim fewer builds on
the basis of fewer attempts, a result on the named pair, or an
unmeasured physical effect. No cost in dollars is implied.
