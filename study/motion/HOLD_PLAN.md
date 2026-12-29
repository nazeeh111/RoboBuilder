# A crossing is insufficient to establish that the robot stops

The two short-deck timing recommendations, the fixed +300 ms control,
the original d2 program, the d3 rail change and the recommendations for
the three other examples are already chosen. Freeze those eight files.
Their original Ramp 1 verdicts are known. The other alternatives must
remain unavailable to the controller. Do not use this audit for selection.

Using `checks.containment.rig` run all eight for ten seconds each on
the **original** 352 mm landing of Ramp 1. Retain the unmodified
multibody dynamics, all joints, cable effects, geometry and learned
parameters of the reference model except the named perturbations.
Repeat nominal, 1 mm lateral, 50 ms late, slow with offset, fast with offset.
The last two settings are the prior independent stopping stress conditions.
No short deck, custom obstacle, ground truth or real build is involved.

Collect wheel centres and motor events at 100 Hz. Starting at the first
sample on or after the original goal time, require 501 consecutive
samples supported in plan, wheel centre height at least 20 mm throughout,
both brakes by four seconds after reaching goal, and a last-second
coordinate range at most 3 mm. Use the existing 25–37 mm rest-height
test on large wheels. Shift those bounds down by 9.72 mm for the
43.2 mm wheels only. The unchanged 20 mm travel floor is conservative
for that last case. Report each disagreement. A centre passing this
test does not prove full tyre support. These scenarios overlap previous
stress conditions. They are an engineering check, not a fresh
generalization sample or an independent source of physical evidence.
