# Inspect the two cases with missing goal-aligned samples

The [3.4 second check](prefix-results.json) retained its failures.
On two P96 settings, the simulator diverged on some later timings.
The engine then returned no goal time. The export starts at that time,
so those records contain zero aligned samples even though both motor
brakes were logged. Keep the original evidence unchanged.

For these two cases only, capture every schedule again. Stop 3 ms
before the earliest delivered brake previously observed on that
restart. Save **all** four centre trajectories at 100 Hz from GO,
even if goal time is missing. Check for no brake, an independently
reported goal, and the same first support loss at least one sample
before the earlier of the ten-second receipts. Compare matching rows
with the original 2.75 s trajectory, and check byte equality across
all five programs. This is a ten-execution numerical diagnostic.
It can establish a common measured prefix only. No new crossing or
hold credit can be awarded. Do not infer physical causation.
