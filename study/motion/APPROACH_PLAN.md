# Can a confirmed early arrival justify testing an earlier brake?

## Reservation before simulation

In the previous [complete timing audit](UNUSED.md) several robots went
over the edge before the earliest screened command arrived. This
follow-up asks if video alone can identify *when* to try an earlier
brake in simulation. We know those outcomes. We will not reuse the
cases or give them to a controller. The earlier [marker experiment](CLOCK.md)
also motivates an ablation against a single unconditional early time.

**The earlier programs are research comparisons.** The original stock
rule is unchanged. A schedule that fails on the standard ramp remains
ineligible for the builder, even if it rescues an easier simulation.
No bench, hardware output, new coding model or new simulator fitting.

* Reserve two new axle placements in the same raised L-motor family.
  V88 uses X = +32 and −56 mm, V96 uses +40 and −56 mm. The earlier
  P drives used +40 and −48 or +56 and −40. Keep 31 stock pieces,
  16-stud rails, level 6, 25 mm gap, the unmarked optical reader and
  the 3.05 s installed brake. Only static geometry and parts checks
  have been attempted on the new arrangements. The general assembly
  writer did not recognize their offsets. Check the pin positions
  and every insertion path against the actual coordinates.
* Reserve six separate nominal panels at 18.7°, 20.7°, 22.6°, 30.8°,
  31.8° and 34.7°. Their modeled rises are 153.6, 166.4, 182.4, 240.0,
  246.4 and 265.6 mm. The previous wheel and timing series used other
  rises. We have inspected the drawings. The incline family and
  simulator are familiar. All images, starts and outcomes on the new
  combinations remain unmeasured until after the decision source is
  committed. Hold both layouts together.
* Twelve stratified settings per panel using `shuffled` with the seed
  `approach-v1/` and the integer nominal tenths. Use the original
  eight `beam_test.BOUNDS` columns, each drawn twice in adjacent
  columns for first and retry. Mirror odd indices. Use the same
  paired inputs on both frames. This makes 72 setting blocks and
  144 assigned starts before qualification. No result-based deletions.
* Screen the nine fixed brake times at 2.25, 2.40, 2.50, 2.65, 2.75,
  2.85, 2.90, 3.00 and 3.05 s on both frames before the new starts.
  Check the exact stock files in the official three crossing trials
  and the previous three ten-second stock stop conditions. Include
  a layout only if its 3.05 s passes all six checks and its mechanical
  checks pass. Report missing assignments. The ordinary optical arm
  uses only the original six times from 2.65 s up that passed all
  six checks. Record the stock status of every resulting command.

## One attempt after a failed hold

Use a normal first film on each admitted layout, with a fixed 3.05 s
brake. The original single nominal strip measures this film. Store
first choices before acquiring any retry data. Use a ten-second
simulation and the previous [five-second hold](PRELOAD.md) rule on
every arm. Retain numerical failures. On each first failure compare
five policies on the same retry setting.

1. Repeat 3.05 s.
2. Direct video correction. If the first film confirmed arrival, choose
   the admitted time nearest 2.75 s. Otherwise keep 3.05 s.
3. Ordinary camera. Require agreement on the retry across every strip
   placement in the previous ±2 pixel calibration bound. Advance only
   to an admitted time at least one frame ahead. Otherwise retain
   3.05 s. This is the primary comparator.
4. Early camera. Use exactly the same observation. Only if every strip
   confirms by frame 18, try an earlier time in simulation. Through
   frame 16 use 2.25 s, at 17 use 2.40 s and at 18 use 2.50 s.
   Otherwise copy the ordinary camera. Keep at least 125 ms between
   observation and request. Never extend the installed time.
5. Always 2.40 s. This uses the same relaxation of the stock rule as
   the early camera and tests whether an earlier fixed time suffices.

The last two options may fail the original fixed program screen. Count
their simulated holds separately from holds with stock-eligible files.
Never offer a failed file as a fixed patch. The camera sees calibrated
strip brightness from RGB frames, their order and the time menu. It
must have no access to trial IDs, motor delay, power, future frames,
poses, rewards or retry scores. Verify matched camera prefixes and
recompute triggers from the saved samples. Log requested and delivered
times separately. Retain solver disagreements for matched commands.

## Analysis

Primary endpoint is the paired change in rescue count for early versus
ordinary camera, including losses. Use 4,096 paired bootstrap draws
within nominal drawing, resampling settings with both layouts and all
arms together. Report a 95% percentile interval in percentage points
over first failures. Keep the original first-pass denominator in
overall task rates. Include strict last-second margin and height,
crossings without hold, failed assemblies, tests and proxy costs per
hold. Count camera use at 0.1 extra unit, the first start at 1 and
a retry at 0.2. The common budget is at most 1.3 units per assignment.
Count shared physical parameters once per block for uncertainty.
Report the audit computation separately. No new part change is allowed.
A result can motivate another simulation or measurement. It cannot
establish physical efficacy or change which program passes stock checks.
