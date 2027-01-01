# What could still fail on a bench?

**Current recommendation.** Begin with an unpowered fit inspection of
Ridge 96 with the 2.49 s brake if a controlled bench becomes available.
Wheel support passed eight simulated checks, but a tyre could overhang by
about 20 mm. Verify physical stopping margin first. Retain the original
simulator. No real trials of the extension have been authorized or run.

| Claim | What the project checked | Evidence still required |
|---|---|---|
| Ridge 96 can be assembled | Stock counts, joint review, 29 nominal insertion paths and [virtual firmware frames](reproduce.md#test-the-controller-without-a-device) | Physical stock, mould tolerances, insertions, tooth phase, shaft drift, lead reach and two-motor electrical loading |
| The new ramp program crosses and stops | Original judge, offset and timing challenges, C++ and separate 3D stress checks | Calibrated 30.02° board, actual grade and lip, load, IR latency, battery state, measured end margin and five-second contained stop |
| A flat roll can select a better brake | [16 simulated settings](../study/harness/README.md#can-a-short-roll-predict-when-to-brake) with five sensor draws each. A single setting accounted for the gain over 2.49 s. | Independently calibrated displacement, timing and end clearance on fresh units. Measure the duration, reset cost and variability of every preliminary roll. |
| The longer chassis or a timing edit rescues a failure | A separately bound simulation verdict for the proposed build | Independent recording of that exact follow-up and same-course controls under equivalent conditions |
| The rope reference is safe to reproduce | Exact program match to the authors' three recorded crossings, a current simulation pass and two schematic chain routes | Independent drum and chain fit, shaft restraint, battery retention, loaded sag, stopping clearance and a new trial for every edit. The kit remains dry only. |
| The printed star wheels fit and carry the load | Closed mesh, compensated bore, volume and envelope compared with CAD | A printed coupon and rotor, dimensional repeatability, strength, mass, shaft play, wiring reach and an independent complete assembly. Dry only. |
| A low-grip or low-speed diagnosis is correct | Matched program and outcome identities, limited historical interventions and virtual sensors | Blind separate measurements of wheel speed, slip, payload and surface, with a controlled intervention that separates causes |
| The reweighted simulator transfers | Frozen residual, grip falsification, [replacement scores](../study/redesign/README.md) and a reproducible independent scoring API | Forecast registered before the next test and scored on different physical hardware with no reuse of fitting clips |
| Fewer real assemblies are wasted | Budgeted replays and counterfactual simulations | A randomized experiment with new hardware, real hours, failed print records, interventions, unsuccessful chassis and uncertainty across independent setups |

## What the repair desk still needs from a bench

Every new **intervention** result in the [motion experiments](../study/motion/README.md)
comes from rendered video or simulation. Physical image checks measure
landmark recovery and the timing of visible changes. They cannot grade
a new timer, wheel swap or visual brake.

| Proposed use | What must be measured independently |
|---|---|
| Separate a program fault from a mechanical limit on the rope | [Competing explanations](../study/cause/README.md) disagree on a program-only swap. Record shaft rotation, drum motion, sag and loaded travel together. Both swapped combinations lack physical trials. Any future configuration needs an independent rule and fit review. |
| Trust an unmarked two-point track | Obtain independent annotations and a fixed camera reference for shake and perspective. Pair search made more wrong matches on [published footage](../study/motion/LOCATE.md). Include missed, swapped and invisible landmarks. |
| Use the fast approach on V88 or V96 | Check the front spacer joints, actual axle spacing and insertion access. Measure GO, wheel arrival, receipt at each motor, delay variation, coast, and the full tyre margin. The [fastest commands](../study/motion/APPROACH.md) failed the fixed stock screen. The additional 2.70 s comparison reused known cases. Keep both outside the builder. |
| Choose P88 or P96 from the measured rise | Independently measure the rise, horizontal crest distance, level section and surface. Check hinge repeatability and physical tolerances. Reserve complete new panels. Record measurement errors, no-build decisions and real assembly time. Randomize the issued plan against the fixed and camera alternatives on matched hardware. Grade every failed hold and missed margin. |
| Advance a preloaded brake on P88 or P96 | Independently assemble the staggered frames. Verify the physical axle spacing, receiver stacking, cable slack and insertion access. Measure command delivery, including packet loss and camera failure. A timing edit in the simulation cannot guarantee an installed brake survives a hardware fault. |
| Use the tyre without a dot | Hold back independent cameras and complete ramps. Blindly annotate GO, first tyre arrival, loaded contact and final support. Test shadows, floor colour, motion blur, shake, glare, exposure jumps and perspective. The three historical checks used assisted marks. |
| Change to four small wheels after a timeout | Confirm the motor joints stayed attached. Compare fixed power and wheel diameter separately, measure loaded radius and height and grade support against an independent contact measurement. The new height test changed a scoring threshold, not the underlying physics. Record ruler error and labor. |
| Decide no time can work | The offline timing audit covers five commands under matching simulated conditions. A new battery, drive level, controller, surface or frame needs a separate experiment. Record the first actual loss of contact against both received motor events. |
| Use motion after a stall to decide whether to rebuild | Matched first and alternative trials of the exact programs. Hold out complete boards and chassis. Film approach, roll, contact and rebound, even on failures. Check sensitivity to calibration, frame drops and GO synchronization. |
| Substitute the larger wheels | Confirm the contact location, loaded tyre radius, grip, gear clearance, actual rise and retention. Count unsuccessful exchanges and minutes spent, including diagnosis and rejected changes. |
| Replace the solid collision box with the placed parts | Measure underside gaps and force or contact witnesses on independent robots. Register both predictions before filming. Score timing, support and calibration on untouched attempts. |
| Use a camera to brake on the retry | Independently measure the hub marker, board limits, exposure and end-to-end delay through the receiver under load. Evaluate jitter, occlusion and disconnects. Test the complete tyre footprint, final margin and a five-second unassisted hold. |

The follow-up with [three raised drives](../study/motion/WINDOW.md)
depends on a precise axle-midpoint marker, repeatable GO detection and
a 352 mm landing. Randomize the fixed timer, selective and always-watch
conditions within each battery and course block. Include a deliberately
changed pace under the bench's existing limits. Record warning time,
camera setup cost and missed readings. On [unmarked views](../study/motion/UNMARKED.md)
blind a second annotator and use an independent calibrated pose source.
Report automatic coverage, track error and manual corrections separately.
Do not infer braking accuracy from a point that was manually replaced.

Keep the dry comparison files isolated from any actuation system. The
125 ms computation allowance, 8 Hz monitoring, red marker and ideal
camera placement are assumptions. A measured trigger supplies no proof
that a real brake fired. Pre-register the trigger and compare a repeated
timer, a timer inferred from the failed film and a live observation under
matched restarts. Charge camera setup, failed readings and the cost of
rebuilding separately. A person independent of selection must adjudicate
physical success.

## Minimum evidence for a comparative trial

The [pilot tool](pilot.md) creates a randomized schedule, locks the initial
program and limits, and audits the records without operating a robot.
It separates missing observations, assembly failures and launched tests.

The packages and scripts do not confer authorization. Use only an approved
rig with a qualified operator, reviewed containment and a power disconnect.
Follow [the field guide](field-guide.md) and each package's TEST.md.
Do not operate the rope or printed reference kits.

Before collecting outcomes, assign whole independent builds and obstacle
setups to development or evaluation and freeze the code revision, stock,
controller versions, allowable operations, principal contrasts and stopping
rules. Establish whether the simulator was calibrated on related footage.
Capture setup dimensions and an unedited time-coded clip for every assigned
attempt. Retain unperformed tasks and failed setups.

For each held-out configuration, use matched blocks with a common coding
model, inventory, energy constraints, rule version, seed and quota. Compare
the upstream control, direct measured video and the experimental controller.
Include the simpler pre-build hint or no-reading policy. Use an identical
first proposal in one analysis to isolate the feedback effect. In a separate
end-to-end comparison let each policy choose its own first design. Do not
pool those estimands. Randomize arm order within blocks, reset the rig and
conceal policy identity during outcome adjudication. Keep human intervention,
assay and fabrication times.

The virtual comparisons allow two attempts, at most one extra reading and
four code calls and official checks. Give every arm equal ceilings and log
unused slots. Use the same physical parts across arms only after equivalent
inspection, resetting and randomized assignment. Never reuse a film for a
different program or count a repeated take as an independent fabrication.

The primary outcomes are completed tasks and unsuccessful distinct chassis
per assigned task. A robot can fail a first program and succeed after a
timing edit, leaving zero unsuccessful chassis. Record that as two tests.
A replacement that succeeds after a failed first assembly leaves one
unsuccessful chassis. Stops before a trial cannot be counted as successes.
Also report failed physical attempts among verified simulated passes,
attempts and realized cost per success, stock and print losses, adverse
events and the number of unscoreable clips. A zero-success cost ratio is
undefined. Report separate crossing and contained-stop endpoints.

Estimate uncertainty with paired resampling by independent configuration or
build family. Include worst- and best-case outcome bounds for missing labels.
Determine sample size before launch from desired precision, physical budget
and pilot variance. Repeating five tests on a single machine does not
substitute for more independent machines. Do not adopt a controller solely
because it abstains more often or improves an estimated probability.
