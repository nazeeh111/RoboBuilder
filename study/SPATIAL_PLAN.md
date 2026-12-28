# Cross-solver stress check

This is a numerical falsification exercise. It is motivated by the
post-failure studies and the possibility of mistaking shared simulator
assumptions for transfer. It cannot establish an improvement in field
success. No additional physical observations are used to tune the model.

Keep the complete controller, the 64-condition prior and the original
three-run approval gate fixed. Use the same 12 accepted assemblies and
programs, 60 hidden configurations and diagnostic readings from the
conditional study. The 3D world is a third model, separate from the
official engine and from the C++ planar screening code. It uses MuJoCo
with an independently constructed scene. Preserve identical task
geometry, 8 Hz camera quantization and the five-second stop endpoint.
Add an unobserved initial yaw within ±3 degrees and lateral offset
within ±8 mm from a separate fixed random stream for each cell and seed.

Extract the original wheel radius, masses and dimensions. Rigidly
couple the two wheels of each axle. Two backdrivable, force-limited
velocity drives approximate motor torque and reflected inertia. Carry
over the original numerical speed alignment factor, with no fitting
to alternate-world outcomes. Keep the original ramp thickness, tilt,
width, endpoint and plateau. The lip and short-deck shifts follow the
same published hidden grid. Model the ramp as fixed and include
the start board. Count a wheel crossing a board edge, a low or tipped
body, rollout beyond the deck, regression back through the goal after
arrival or failure to hold as a failure. Never reinterpret a numerical
error as a physical failure.

Before any hidden run test only a nominal development Ridge 96 and
a no-power control. Fix technical problems at this stage. Freeze the
implementation before scoring. Score the 720 trials at 1 ms. For the
first seed of each of twelve cells recheck all twelve controls at
0.5 ms and report any disagreement. Report the full 2D versus 3D
cross-tabulation and which cells or programs are responsible.
No parameter changes, cell replacement or outcome selection on results.

Use the same constrained Qwen3 model for every policy, paired first
calls, two attempts, up to four program proposals and one optional
measurement under the original cost budget. Use the same harness as the
Linux replicate, allowing exact prompt reuse within this execution.
Score upstream control, direct camera, active, conditional retry and
conditional retry with measurements disabled. Keep failed simulations,
missed rescues, inspections, fabricated chassis, uncertainty and costs in
view. Report the change in the conclusion, even if all solvers agree
or a promising method fails on this test. No physics model is promoted.
