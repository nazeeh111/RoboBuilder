# Earlier braking and selective measurement on held-out ramp geometries

The [first restart test](LANDMARK.md) is closed. Ten live failures all hit
2.85 s. Four extra successes from observing the retry occurred where the
first film timed out. These are development observations from now on.
Do not reuse their cases or report this choice as prospectively learned
on those cases. Nothing here changes the earlier decisions.

## Freeze before any trial

Reserve six nominal slopes, **23, 26, 28, 32, 33 and 35 degrees**. Use
the pinned generator with the actual stud-constrained geometry, hinge,
stock 352 mm landing, two L motors, matched tyres and a 25 mm start gap.
Use E104 and T112 plus the new rear-biased **G104**, with the 31 pieces
of E104 and drive modules at +48 and −56 mm. There have been no
trajectories of this layout or any of these paired settings in this
experiment. The first two frames are now known. Report G104 separately.
This tests related slopes, not unrelated obstacle types.

Use eight independently stratified paired settings per slope shared by
all three layouts. Keep the order and ranges of the ten columns in
[the preceding plan](LANDMARK_PLAN.md). Use `shuffled` with seed
`window-v1/A` where A is the integer nominal slope. Mirror odd indices.
The two attempts have independent drive, delay, mounting and calibration
draws. Every arm has the same first start at 3.05 s and the same single
restart opportunity. Keep all first holds and withhold all retries for
them. Preserve the earlier five-second hold criteria, ten-second
simulation and camera clock. Keep divergent and incomplete runs.

## Compilation and learned measurement choice

Retain all previous exact qualifications. Submit G104 to the same gate.
Also submit 2.25, 2.40, 2.50, 2.65 and 2.75 s on all layouts before any
new custom run. Exclude and report a layout if any original required
slot has no stock pass. For each eligible layout form a list of all
qualified event times, excluding the two comparator-only timers.
For a trigger, take the first of these at least 125 ms after the current
sample. Keep the old 4.05 s deadline. A missed live trigger is a failure.
Invalid evidence cannot start an edit. No fallback to an untested time.

Fit one integer cutoff on the earlier paired development data only.
Use the first crossing frame as the score and encode a timeout as 32.
For every integer cutoff 0 through 33, use the live decision at or
above that score and the first-film time below. Maximize the number
of held retries, then minimize live readings, then prefer the larger
cutoff. Preserve the whole fit table and check stability by leaving out
each development angle. The new programs use the newly qualified slots
regardless of which source supplied the trigger. Freeze all choices
before generating any new retry. No development outcomes are supplied
to the deployed policy.

## Matched arms

1. Repeat the original 3.05 s timer.
2. Use the first film to set a new timer, with the earlier +300 ms rule
   on timeout. This control also has the expanded menu.
3. Observe every retry with the old 2.85 s minimum.
4. Observe every retry with the expanded menu.
5. Use the learned cutoff to choose between arms 2 and 4.

Each arm pays for the same one assembly and each attempt it uses. Also
report a separate cost with the existing 0.10 measurement price for
acting on a retry stream. Log guard failures, missing actions, actual
retry observations and unspent trials. All arms share the qualification
bank. Render the stream in the evaluation harness even where ignored.
An identical program in the exact same restart may be scored once and
charged separately to each arm that selected it. Bind each credited
program to its actual design and verify its entire causal camera prefix.
A static early brake, an old live brake and an expanded live brake
may share a trajectory only when the measured prefixes and resulting
commands agree. No second observation in the static choice.

The primary contrasts are expanded versus prior live control and
selective versus always measuring with the new slots. Show first-film
and unchanged controls and the changes by angle and frame. Use rescue
counts among failures, total holds, crossing-only false passes, failed
assemblies, trials per success, cost per success and 4,096 percentile
resamples of paired settings within angle with all frames together.
Do not interpret a zero difference as proof of equivalence. A trial of
this controller on real hardware still requires independent approval,
latency and support measurements.
