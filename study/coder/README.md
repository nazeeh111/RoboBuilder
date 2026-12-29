# Native Cross verification

[The released command-line client, task and Unix broker](../../robobuilder/harness/task.py)
reproduced **all 16 decisions** used by the coding experiment. The
[full Linux run](https://github.com/nazeeh111/RoboBuilder/actions/runs/52416035359)
used the [verification revision](https://github.com/nazeeh111/RoboBuilder/commit/0714ccae2e4b8eeb9d48c86a8e1bb56ccc0ff4df)
with all 183 upstream engine blobs pinned. This is a post-study
[consistency check](BROKER_CHECK.md). All designs were already known.

| Stage | Result |
|---|---|
| Validated and charged | 16 of 16 files, one slot each |
| Cross submissions accepted | 12 |
| Rejected | Four stuck in the plain trial |
| Reliability checks for the passes | All 24 matched including times |
| Plain-run camera sheets | 32 distinct hashes |
| Shared Ridge 96 programs | All four camera hashes matched the [earlier run](../harness/results.json) |

The client stored a snapshot of the exact bytes it simulated. On each
acceptance we checked the saved submission as well. For a rejection we
checked the broker's automatically retained best attempt. Each plain pass
triggered the 1 mm offset and 50 ms delay checks. On a plain failure the
native client skips both. The earlier headless scorer ran all three even
on failures. This explains why the 16 proposals required 40 trajectories
through the broker and 48 through the headless scorer.

[The numerical receipts](cross.json) retain every program and course
digest, verdict, failure reason, charged slot, nudge result, time and
camera sheet hash. Only two named camera hashes are needed per program.
The broker closes the Cross phase after acceptance. We therefore run
one fresh slot per distinct file and deduct each use from the same
four-slot outer budget. A policy cannot change the slot cost by reusing a
response. The live verifier needs Linux and a renderer.

`python checks/broker_replay.py` reconstructs the decisions using those
responses and the recorded Qwen3 calls. It requires matching prompts,
programs, accepted attempts, actions, paid sensors, outcomes, cost and
wasted chassis for every assigned arm.

The [replay ledger](broker-replay.json) checks all 900 arm episodes
across the two studies and both processors. Of 3,073 logical program
checks, 1,620 were rejected and 1,453 led to virtual attempts.
The initial Linux verification covered the first 600 arm episodes.
The completed Mac follow-up adds 300 offline replays of the very same
broker decisions. No additional recordings were made.

The model receives the same
measured camera values as before. It has no image encoder. A matching
replay verifies the bounded control and simulator interface. It does
not reproduce an unconstrained proprietary coding session or add a
single field observation.
