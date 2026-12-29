# Repeating the coding studies on a second CPU

This [clean Linux run](https://github.com/nazeeh111/RoboBuilder/actions/runs/52291054028)
used the same GGUF digest, llama.cpp release, CPU thread count, language,
program hashes, resource bounds, seeds and exact hidden banks as the Mac.
The CPU implementation differs. It started with an empty reply cache.
[Check plan](../REPLICATION.md)

| First study | Solved / 50 | Failed tries / tries | Unsuccessful / built chassis | Readings | Cost |
|---|---:|---:|---:|---:|---:|
| Upstream control | 14 | 74 / 88 | 36 / 50 | 0 | 57.6 |
| Direct | 14 | 74 / 88 | 36 / 50 | 0 | 57.6 |
| Active | 15 | 69 / 84 | 55 / 70 | 22 | 75.0 |

The Mac and Linux runs share 60 identical prompt and grammar keys
for the first study. Of these, 56 produced the same program. A single
different choice can lead to a different prompt later. The two platforms
chose the same first chassis and program in 30 of the 50 episodes in
each arm. All 50 active outcomes agreed and 49 of 50 control and direct
outcomes agreed across platforms. The active arm again reduced failed
tries and increased hardware waste. Against direct feedback its success
contrast was +2 points, paired 95% interval 0 to +6.

For the second study the conditional controller solved 29 of 60 cases,
as did its no-reading ablation. It left 43 unsuccessful chassis against
32 for the ablation. The difference per assigned task was +.183 with
paired 95% interval 0 to +.383. See [the full table](../spatial/README.md)
for the same scenarios under different physics.

The first study used 90 distinct replies, the second 137. The union is
209 replies, with measured runtime 753.548 s. The [saved calls](completions.json)
make both replays exact. A fresh inference is not guaranteed to match,
even on the same named model. The source cache contains only programs,
timings and counts. These CPU runs are sensitivity checks on the same
simulated scenes and must not be pooled as additional observations.

In the [completed Mac follow-up](../rescue/README.md) both conditional
arms solved 28 cases and differed by the same 11 unsuccessful chassis.
Of 91 shared inference keys in this study, 88 produced the same source.
First accepted programs were identical for 36 of 60 assignments.
Task outcomes agreed on 59 of 60 assignments for each conditional arm,
the control and direct feedback, and all 60 for the earlier active
controller. See the [paired CPU audit](comparison.json).

[Initial study](coder.json) · [Conditional study](rescue.json) ·
[Recount](../../checks/portability.py)
