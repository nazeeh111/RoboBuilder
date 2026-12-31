# A height check that presupposes the old wheel

The [registered study](MOUNT_PLAN.md) uses the same recorder and
hold test for both wheel sizes. The [independent reference tests](mount-reference.json)
completed after the policy and first starts were fixed. All 18
small-wheel reference trajectories crossed. All 18 failed the original
stop test. Examining the nominal records exposed a measurement issue.
The near-stationary wheel centres are about 21.54 mm above the surface.
The smaller tyre radius is 21.6 mm. The inherited final-height test
requires 25–37 mm, a range that excludes an ideal stationary small
wheel. The larger tyre has a 31.32 mm radius.

This supplement follows the reference findings and the start of the
retry jobs, before collecting or examining any **mount retry results**.
It supplies a secondary analysis. It cannot retroactively change
the initial policy, primary outcome, cost, action list or reference
approvals. Retain the original unadjusted scores in full.

* Registered endpoint. Apply the inherited test to both assemblies.
* Radius adjustment. Compare the final one-second heights with the
  same allowance relative to the wheel radius. This is the original
  [25, 37] mm band translated down by 9.72 mm for the smaller wheels.
  The absolute 20 mm minimum throughout the full five seconds remains.
  The effective final band for small wheels is [20, 27.28] mm.
  Every other requirement, support trace, actuator deadline, 3 mm
  motion bound and missing-data rule is unchanged.
* Tight sensitivity test. Require all last-second centres within
  1.6 mm of the installed radius on both wheel sets, retaining the
  unmodified support and motion requirements. Keep the same start
  cohort for every comparison. Report any initial hold that would
  fail this tighter band. No additional retries can be inferred.

The adjustment tests whether a wheel-size mismatch in the **measurement**
can obscure a real simulated difference. It is not independent physical
validation of a new simulator or a safety test. A failed primary
reference must stay attached to each wheel comparison. An operator
would still need to measure tyre deformation, loaded radius, rim
clearance, ground contact, joint security and braking on the real rig.
