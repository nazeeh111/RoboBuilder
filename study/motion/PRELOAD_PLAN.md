# Can a camera improve a brake that is already installed?

The [unmarked sensor](BEAM_PLAN.md) rescued 29 of 46 failed starts in
the perturbed simulator. The later stock screen would have accepted
only nine of those particular decisions. A useful controller should
start with a finite brake in place, stay within a checked set of
programs, and show which timing claims survive errors in pointing at a
landing. A calibrated camera can fail. No powered trial is authorized.

## Reservation before stock screening

Use two new 31-piece, pin-mounted L drives, with 3703 rails, a raised
deck and 32020c01 wheels. The axle positions in mm are **P88** (+40,
−48) and **P96** (+56, −40). The two motors move with their respective
axles. The front drive is inset farther on P88 and the rear drive is
inset farther on P96. Static part, position and insertion checks on
these coordinates passed before reservation. No new trajectory or
stock check has been seen. They belong to the same broad family as
B88. Do not count them as independent families.

Screen the complete stock menu for each frame before the first
perturbed run. From a 25 mm gap use level 6 at GO and brake at 2.65,
2.75, 2.85, 2.90, 3.00 or 3.05 s. A slot requires all three upstream
crossing tests and a five-second support check in all three reference
conditions in [the drawing study](SLOPE_PLAN.md). Check every part,
pin hole, program, channel and collision-screened insertion. Keep
rejected times in the ledger. The 3.05 s slot must qualify for the
layout to enter. Report any missing layout and assign no success to
it in the overall release accounting. Do not replace it. No parameter
calibration, hardware exchange, code model or new part is permitted.

Test the admitted frames on nominal 20.3°, 24.8°, 27.3°, 29.7°, 31.4°
and 33.6° with the same hinged ramp generator, rubber mat and 352 mm
landing. These are new settings, some near earlier drawings. Use six
settings per slope shared across frames and the same eight first and
eight retry columns, reflection, imaging and bounds as in
[the bare-camera study](BEAM_PLAN.md), seed `preload-v1/` followed by the
nominal angle in tenths. Use the perturbed calibration and a fixed
side view. Save the reader, worker, plans and matched policy code
before the starts. Deposit all first choices before scoring the retries.

## A bounded intervention

Run 3.05 s first. Permit one restart per failure. Reuse a successful
start in every arm. The active camera gets the two near-plane points,
axle spacing, eligible times and one unmarked frame at a time. No
future pixel, restart label, frame identity, trajectory, command delay,
offset, speed, slope, fall or outcome enters the reader. The predefined
level and brake are loaded from the start. The camera may only
**advance** the brake. No signal, invalid contrast or insufficient
time leaves the 3.05 s program in place. Never delete that fallback
or inject a command retrospectively. Require at least 125 ms from the
last consumed frame to the requested earlier time. The simulation
adds the same delivery dynamics to the actual commands in every arm.

1. **Repeat** keeps 3.05 s.
2. **Early** always chooses the earliest eligible time.
3. **Direct** chooses the eligible time nearest 2.75 s if the first
   film crossed the unmarked line by 3.05 s. Otherwise keep 3.05 s.
   Break ties in favour of the earlier clock.
4. **First** reuses the earliest eligible time at least 125 ms after
   the first film's nominal event. Retain 3.05 s if too late or absent.
5. **Live** repeats the same decision from the retry's nominal camera
   in the loop.
6. **Guard** considers the whole ±2-pixel horizontal error on each
   endpoint and ±2-pixel vertical error. Bound each possible rounded
   strip position, centre height and row spacing using interval
   arithmetic, including the endpoints. Evaluate a conservative
   Cartesian superset of the possible detector geometries. Use the
   first eligible time at least 125 ms after **every** geometry has
   reported a valid event. A single invalid or missing event is
   sufficient to keep the preloaded program. All readers use the
   existing brightness and approach thresholds. Preserve disagreement
   with nominal. No claim that every actual optical disturbance fits
   this family.

The last two policies each pay for one additional camera observation
when a retry is attempted. Other arms have the same ceiling and can
leave it unused. Reuse identical fixed schedules within a setting.
Execute live policies with their actual readers. Preserve each distinct
execution, including fallback, late signals and solver divergence. Do
not claim a repeated execution of an identical program is an independent
sample. Include the 12 stock screens and their reference checks in
the design accounting shared by all policies.

## Scoring

Use the same 501-sample support test at 100 Hz as in the original
[unmarked study](BEAM_PLAN.md). Preserve every available support
window and both brake receipts. Also report the stricter diagnostic
of at least 31.32 mm of wheel-centre clearance on **every side during
the last second** and a final height within 1.6 mm of the radius in
addition to the original screen. This is an extra geometric margin.
It cannot rule out tyre deformation, omitted cables, or housing contact.

Primary contrast is Guard versus Direct on failed starts. Report
Guard versus Repeat, Early, First and Live even if simpler is better.
Count rescues, losses, retained fallback, cost, false crossings and
unsuccessful assemblies. Use the same units as the bare study. Give
paired 95% ranges with 4,096 resamples of settings within each slope
and both frames together. Also report changes by drawing and frame.
No equivalence test, selection among endpoints or transfer claim to
physical machines. A new MP4 is a dry input. Do not issue an
unreviewed command on the strength of a recording.
