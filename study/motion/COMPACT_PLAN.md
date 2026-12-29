# Can the same repair transfer with a different load path?

The 216 M-motor cameras and alternative outcomes are now known.
The original and additional large-wheel M-motor programs never qualified.
The clearance rule tied timing on rescues but refused 31 additional retries.
Do not replace that study or adjust the original controllers. A light
plate on each beam clears the motor housing so we can test the same
mechanism with shorter pinned L drives and matched wheels. Only static
fit and part counts are known about these layouts. No simulation of
these builds or new profiles has been observed.

## Reservation before any qualification

Use L80 on two 12-stud beams and L88 on two 14-stud beams with the rear
module one stud inwards. Add one 3710 plate per spacer under the deck.
Use 43.2 mm wheels at Y = −60.8 and 43 mm or 62.64 mm at −56 and 38.5 mm.
Keep the L motor sockets on the right, 8 to 24 drive, 25 mm start gap,
31 pieces, original 40-piece and 400 g limits. Submit every combination
of these chassis and the six schedules per size in `forge/repair/compact.py`
to the unchanged three-trajectory Ramp 1 validator. Keep each rejection.
Require two accepted small programs per starting frame. No substitutions.

Reserve all configurations, programs, simulated films and recommendations
for these three obstacle families. Use only the part-based 3D stress
judge for the main comparison here. Coordinates are millimetres, with
flat approach to zero and the landing appended at the final point.

* `seam` is flat from X = 0 to 455 with rounded thresholds at X = 120,
  250 and 375, radii 0.4H, H and 0.6H. H varies from 7 to 18 mm.
* `bridge` rises to H at X = 105, stays flat to 220, falls to 0 at
  360 then stays level to 435. H from 40 to 100 mm.
* `trough` descends to −H at X = 115, stays flat through 215, rises to
  +22 mm at 405 and remains level to 455. H from 25 to 80 mm.

Draw 16 strata of each family, using the `CONTACT_PLAN.md` ranges and
algorithm with a fresh seed `compact-v1/` + family per table. Use
`compact-placement/` + family/index/seed for placement. The dimension,
landing and drawing are supplied, with zero hidden condition data. Use
the same 117, 283, 419 repeats, first programmed by (index + repeat index)
modulo the accepted small schedules. Both chassis share each drawn
condition. Up to 288 starts. Recheck seed 117 at half step.

## Comparison and guardrails

No refitting the earlier rules. Apply the same four clearance comparisons
to this new inventory and let them consume the generic section, with
signed parts at their correct stations. Retain the original motor-level
speed law and geometric clearance and powered plateau tests. Add an
explicit abstention for an out-of-view start. Treat wheel exchange as
a whole additional build. A program change is free of assembly cost.
Do not substitute even a successful schedule for a failed choice.
Report all arms, all registered settings, a paired 4,096-draw bootstrap
of whole settings, both solver steps, and number of wheel sets wasted.
Primary questions are whether the clearance test beats direct video
repair on rescues without higher unsuccessful chassis count and how it
compares with timing alone and indiscriminate swaps. Retain the same
one-retry cap, 0.8 per chassis, 0.2 per trial, stock and execution rules.
Publish the controlling code before camera acquisition and choices before
any alternatives are run. The first two studies prompted this design.
It is a new simulation transfer check, not replication in hardware.
