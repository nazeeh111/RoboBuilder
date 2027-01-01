# Inspect the instant of lost support

This diagnostic follows the complete [unused timing audit](unused-results.json).
Six cases there lost support at the same sample before all five delivered
brakes. Four stayed stuck. Two settings on P96 were missing one or more
support windows because the ten-second solver diverged. All twelve
remain failures. This check will never impute the end of a trajectory.

For every case without a hold in any admitted program and with a
recorded support loss on the earliest program, rerun **all five** fixed
schedules on the same restart. There are eight cases, giving 40
short runs. Stop after 3.4 s. Save a common prefix of four wheel
positions at 100 Hz, starting at the simulated goal and ending before
the earliest of the five delivered brakes. Capture all available
samples even if the short run diverges. Read no camera or controller.
Do not use this evidence to edit the schedule, acquisition or scores.

Check whether the prefix reaches the same first support violation,
after the goal, at least one sample before the earliest brake. Require
independent receipts on both motors and no divergence up to the loss.
Record exact prefix agreement and worst positional difference among
the five programs. If the earlier loss cannot be reproduced, keep that
case unresolved. Do not infer actual contact, a physical fall, or
failure of a program outside this menu.
