# After the crossing

The official simulator can credit a crossing when the robot subsequently
leaves the goal. See [the straight-course branch](../robobuilder/core/obstacles.py#L1591).
In our first two challenge videos the original program lost front-wheel
support before its brake. The shorter program appeared to stay up. We have
already seen those videos. This is an engineering screen on a development
course, outside all scored policy experiments. Do not tune the historical fit.

Use all twelve stock, approved programs in the decision library. Apply the
existing supply and late-command conventions without changing the engine.
Run the unmodified MuJoCo simulation for 10 s after GO, even if the official
verdict has already been issued. Sample part origins at 100 Hz. Keep the
official verdict separately. Check a five-second window from the first
crossing. A missing crossing, incomplete window or failed official verdict
cannot pass this additional check.

For this screen require all four wheel centres inside the 352 × 304 mm
plateau over the whole window. Require centre heights at least 20 mm
above the plateau and 25 to 37 mm above it over the last second. The
model tyres have a radius near 31 mm. Require the x, y and z travel
range of each centre over the last second to be at most 3 mm on each axis.
Require logged brakes on both motors by the start of that final second.
These are design checks for support and approximate rest. They are not
measurements of contact force, full body clearance or safety ratings.

Use four selection conditions. Supply factors and additional delays in
seconds are (1, 0), (0.945, .03), (1.06, .075), (1.11, .10). Give priority
to a contained stop both at nominal and at the known fast challenge. Then
rank by the number of contained settings, lowest final edge clearance
among successful settings, pass count on the existing 64 planar controls
and finally ascending program key. Never accept an unqualified or missing
program. Do not trade away a nominal stop to gain another scenario.

Freeze this ranking before generating outcomes. After the selection
is saved, verify the top program and previous recommendation on four
additional conditions. Use a nominal 1 mm offset, a nominal 50 ms delay,
a 0.97 supply factor with a 1 mm negative offset and 65 ms delay, and a
1.085 factor with a 1 mm positive offset and 90 ms delay. Do not choose
another program on the basis of these four tests. Report every missed
stop and preserve the initial package for comparison. These tests are
only computational, on the same course and engine.
