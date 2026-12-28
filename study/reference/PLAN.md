# Recheck two verdicts that did not reproduce

The original authors’ [quick self-test](https://github.com/nazeeh111/RoboBuilder/actions/runs/52338276042)
returned 8 of 10 matches on a new Ubuntu 24.04 runner. All seven smoke
tests passed. Bumps stopped in the plain run and Wall failed its offset
test. Both reasons name a released stud joint. These failures must
remain visible. This is a reproduction audit, with no simulator tuning.

On another clean runner, repeat the entire historical three-trajectory
verdict for both designs. Record Python, machine architecture, MuJoCo,
NumPy, CPU model and parameter digests, plus the reported masses, times
and failure details. Repeat just the two disagreeing trajectories with
Python process hash seed 117 to probe sensitivity to unordered containers.
Do not change the stud variability seed (0), physical parameters, submitted
files or historical rules. The follow-up trajectories test stability,
not acceptance of replacements. Do not assume that any two machines have
the same arithmetic or infer why the published verdict changed.

Keep the original gallery and trial studies tied to the authors' accepted
submissions. Report how removing an unstable acceptance would affect
their physical rates. Recompute the matched menu comparison excluding
unstable cases if they had entered it. Do not alert a controller to a
changed outcome without re-running its later decisions. No case can
receive a second physical label from this exercise.
