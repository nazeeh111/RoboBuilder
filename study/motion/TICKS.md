# Clock resolution correction

[The first gate run](https://github.com/nazeeh111/RoboBuilder/actions/runs/52547810796)
passed three files and stopped before simulating `pair-112-8x24-d5@2200`.
Stretching the intermediate event produced 1.601 s. The upstream
`run_program` emits this at 1.61 s. The stock inspection requires
the timestamps in the design to match the bridge timeline exactly.

The compiler now records the requested and emitted values, serializes
the existing engine's firing times and checks that replay is identical.
Only the intermediate events can move, by at most one 10 ms tick.
No program level, selected brake time, geometry, scoring rule or first
video was changed. The failed run produced no held-out retry outcomes.
The same gate reruns all 35 distinct proposals. The first three complete
checks in the stopped job are extra verification costs. Only one
logical check per proposed edit is charged in the comparison.

The prospective F104, R104 and M112 designs contain a launch and
a brake with no intermediate event. The timestamp correction cannot
change their plans. The raw requests and code remain pinned in Git.
