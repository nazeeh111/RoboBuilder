# Does the correct drawing change the earliest useful brake?

The [expanded timing study](WINDOW.md) has ended. Its remaining 12 live
failures were confined to nominal 23° and 26°. The reference ramp had
rejected all candidate timers below 2.75 s. New question for the
simulator, before changing another piece of hardware. Does the
**choice of screening course** incorrectly exclude useful programs?
No result here can change any earlier approval, physical label or
training record.

## Reserve before screening

Take nominal angles 18°, 20°, 22°, 24.5°, 26.5° and 29.5°. Keep the
stud-constrained actual slopes, elevation, hinged 460 mm panel, rubber
mat and 352 mm landing from the upstream ramp generator. These are
new configurations, related to the earlier ramps. The 29.5° point is
close to the 30° reference. Retain it even if the comparison ties.

Use G104, previously tested, and **J96**, a new 31-piece raised drive
with two 3703 rails and both wheel shafts one stud in from the end
positions, at ±48 mm. The motor centres are ±32 mm. All other parts
and placements follow the raised G104 with the entire rear drive
moved in one stud. Static checks already found a 96 mm span, stock
legality and no design warnings. No J96 trajectory has been observed.
Verify the insertion sequence. Use both L drives on channel 1A,
level 6, start gap 25 mm and a 3.05 s initial brake on both frames.

Predefine 8 settings per slope shared across both frames. Use
`shuffled` with the 10 paired columns and bounds in the [previous
test](WINDOW_PLAN.md), seed `screen-v1/` followed by the integer
nominal angle in tenths of a degree. Mirror odd indices. Draw the
retry separately. Preserve starts and all failures, including unreadable
images, incomplete trajectories, solver failures and missed deadlines.

## Equal qualification budgets

The main comparison uses the same pinned full dynamics, program bytes,
numerical clock, static inspection, stock and solver settings. No engine
parameters are fitted. For each screening course and frame, run the same
fixed schedules at 2.25, 2.40, 2.50, 2.65, 2.75, 2.85, 2.90, 3.00,
3.05, 3.15 and 3.35 s. For each, run nominal, +1 mm lateral and
+50 ms command delay, continuing to ten seconds. Capture both goal
credit and a separate [100 Hz hold test](HOLD_PLAN.md). Reject
incomplete runs and retain the reason. That is 33 screening runs
per frame per drawing for any rule, with shared results cached.
The unchanged stock screen can be reused across slopes, so report
actual distinct computation and the equal logical allowance separately.
Require successful reference crossing on the initial timer for both
layouts or disclose the exclusion before acquisition. On G104 check
agreement with prior original qualifications. The new study uses the
public CrossSim custom specification interface and a separate recorder,
not the official acceptance wrapper.

On every failed start compare one allowed retry per arm. A successful
start costs one trial and receives no change.

* Repeat the original 3.05 s timer.
* Use an adjacent timer directly from the first film. Subtract 300 ms
  if the marker reached the geometric line by 3.05 s. Add 300 ms
  otherwise. Stop on an invalid marker. This is a diagnostic control
  with both bounding timers, independently of the admission screen.
* Use the camera on the retry with the **stock** drawing and require
  three crossings for a slot.
* Use the same camera and the **measured** drawing for screening,
  also requiring three crossings.
* Repeat both live policies requiring three full holds for a slot.

For every live policy, the reader always gets the actual wheelbase,
measured crest, calibration and the same image opportunity. Only the
set of eligible times changes. Include the initial time among possible
brakes. On the first visible crossing use the earliest eligible time at
least 125 ms later. With no available slot the controller abstains.
A 4.05 s terminal deadline in the simulation is never a proposed action.
An attempted retry with a missing reading or no remaining time still
uses its slot. A completely empty menu withholds the retry up front.
No further purchases or model calls. Apply all controls even if the
first trial dropped or diverged. Charge a camera observation to every
live retry. All starts and retries use the same actual obstacle within
a case. The stress settings, goal verdicts, retry labels, fuel and
filenames are hidden from the optical process. Save the first records
and arm instructions before attempting any alternative.

## Endpoints

The primary contrast is actual drawing versus stock at the crossing
screen among all first failures. Secondary contrasts are changing
the screening endpoint to a full hold and comparing with direct and
unchanged feedback. Use 4,096 paired resamples of complete settings
within angle with both layouts. Report under-support after crossing,
missing readings, actual and omitted retries, unsuccessful chassis,
tests per success and costs as in the previous study. Count how often
an emitted successful program would have failed the other screen.
New angles are the intended transfer dimension. Report the new
chassis separately. All results are simulation conditional on the
model. No physical outcome, hardware permission or approval for a
stock course follows from a successful custom simulation. Preserve
stock approvals on all existing user-facing repairs.
