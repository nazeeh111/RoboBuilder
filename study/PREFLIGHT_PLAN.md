# Can one flat measurement choose a better stop?

## Why this is a new question

The old crossing judge and the five-second support screen can both give
credit with a tyre projecting past the edge. The selected `d0` programme
showed about 20 mm of potential overhang at high supply and 12 mm at low
supply. Repeated runs count against the budget. This experiment asks if
an extra measurement can buy more space at the edge. It does not change
the recommended fixed kit or any previous study.

## Lock before measuring

The released simulator, the four original [selection settings](CONTAINMENT_PLAN.md),
Ridge 96 hardware, `d0` and `d4`, and their results are already known.
Before computing new outcomes, reserve the following sixteen whole
operating cells. The four subsequent checks of the previous study are
excluded from fitting. Test outcomes for all programs, calibration
rolls and all repeated noise draws in one cell stay together.

Use Python Random seed 992803, eight shuffled stratified points for each
of two regimes. Controlled units have supply scale 0.985–1.025,
uncertain units 0.941–1.114. For both, independently stratify delay over
0–0.110 s and lateral start offset over −1.5 to +1.5 mm. Use supply,
delay and offset in that order. Schedules change after launch, so the
first half second cannot identify later command delay. Never regenerate
a cell based on how easy it proves.

## Program and outcomes

Check one additional fixed schedule, `early`. It drives the same two
motors at level 7 from GO and requests braking at 2.39 s. This is
100 ms earlier than `d0`. Same 25 mm start gap. Admit it only on
successful official plain and two nudged checks, static stock and
review. If it fails, keep the result and use the other two programs.
The same closed deterministic compiler proposes these options for all
arms. No further coding model calls are allowed. This isolates sensing
from the separate matched coding experiments.

Keep the previous five-second wheel-support, final rest, and brake
requirements. Additionally require the estimated final tyre envelope to
have 3 mm spare to each edge. Use the front and rear centre limits
minus a 31.32 mm radius, and lateral limit minus a 10 mm half-width.
Subtract the full measured peak final-second drift on a single axis from
all three clearances to bound the entire last second. This is a
straight-running tyre approximation. It does not check the complete
robot or prove a real stop. Report crossing and this stricter proxy
separately. Include all failures and charge the attempt regardless.

## Measurement and frozen decision

A separate diagnostic on the same virtual robot starts 250 mm farther
back. Read mean wheel-centre travel from GO to 0.5 s on the approach
in the released simulator, with no entry into the ramp. Return a noisy
displacement. Use a Gaussian reading error with standard deviation 1.5 mm
and five independent draws per cell using string seed
`flat-v1/{cell}/{seed}` and the five existing order seeds. These are
repeated observations of the same underlying scene, never extra
independent robots. The flat test is stopped numerically. This does not
supply instructions or permission to perform it physically.

Learn a finite table of joint motion readings and outcomes from the four
old selection settings. Use a uniform prior on those settings for the
uncertain group. For controlled units put .98 on nominal and .02/3
on each other setting. Choose the program with the largest predicted
probability of the stricter endpoint. Break ties in order `d0`, `d4`,
`early`. Integrate the expected value of observing motion with a fixed
0.25 mm grid from −7 to +7 standard deviations around the extreme
training values. An extra success is worth five units. The chassis costs
0.8 units, the ramp trial 0.2 and the optional reading 0.1. Request a
reading only on positive expected net gain. No controller can use the
cell index, actual parameters, or test outcomes when choosing.

Compare four policies on the same starts with one chassis, one
ramp attempt and at most one paid diagnostic each. Use fixed `d0`,
a learned choice without a measurement, always measuring, and
measuring only at positive expected net gain. Save the fitted state and
actions before simulating the new ramp outcomes. Score total successes,
failed chassis, false simulated passes on the declared endpoint, total
tests including the diagnostic, proxy cost, utility and uncertainty with
paired resampling of whole operating cells. Compare conditional sensing
to fixed `d0` and to no sensing. Also rerun decisions using the same
standardized errors at 0, 3 and 6 mm reading noise, holding the assumed
model fixed. Do not choose a noise level or policy from the results.

This is a transfer check across controlled settings of one simulator.
The measurement model, cost, utility, regime information, and tyre
approximation are assumptions. Do not infer a reduction in physical builds.
