# Replaying the wheel and timing experiments

Use a **full clone** and the [runtime instructions](../../docs/reproduce.md).
The offline commands below re-evaluate deposited observations. They
do not use a device, run a model, or fetch physical footage. Use Python
3.12 and Node 22 or later.

```sh
python checks/pin.py
python -m checks.motion.replay --scores-only --out out/check
python -m checks.motion.pixel_parity
python -m checks.motion.timing_audit --out out/TimingAudit.html
python -m checks.motion.approach_view --out out/Approach.html
python -m forge investigate --out out/Rope
python -m checks.motion.distribution
```

The [history checker](../../checks/motion/after.py) verifies the revision
sequence, source bytes, absence of the next evidence files before
acquisition and the exact selected records. It regenerates the later
tables, including CSV row order and every registered failure. Git
history documents the order of deposits. It cannot prove the absence
of prior knowledge. Pairings within a study stay together. Some
studies deliberately reuse cases. Never pool all rows as independent.

| Experiment | Plan | Controller or test setup | First evidence | Grade |
|---|---|---|---|---|
| [Drawing](SLOPE.md) | `f203493` | `648e062` | `d9b61ba` | `e0f4dd3` |
| [Unmarked tracks](RETURN.md) | `9c1ca6d` | `f8b4a3a` | `545c535` | `3f2a038` |
| [Clock stress](CLOCK.md) | `2b264fe` | `76af452` | `377e4cf` | `9024acf` |
| [Tyre camera](BEAM.md) | `803cb5e` | `42d27ee` | `822b25d` | `baf6558` |
| [Wheel exchange](MOUNT.md) | `bc7edde` | `f1340c9` | `9983612` | `999a7e5` |
| [Rise measurement](RISE.md) | `564c02e` | `94b1fe5` | `f1e7ed9` | `ca55c4d` |
| [Preloaded stop](PRELOAD.md) | `ba9cf3b` | `050fac9` | `79b9036` | `780bd94` |
| [Drive selection](COMMISSION.md) | `3252932` | `3252932` | `4f885e0` | `82a23d6` |
| [Forward search](LOCATE.md) | `e077d11` | `4d66df1` | `b8e0b96` | `2f9e937` |
| [Fast approaches](APPROACH.md) | `10c129d` | `89e16b9` | `02aad70` | `73978b9` |

The [additional 50 ms step](TICK_PLAN.md) was planned at `5e6509b`
after the approach results. It was deposited at `753a99d` along with
the eight replay clips. The [rope check](../cause/README.md) has a
separate nomination and held-out prediction record.

The original [tyre timing references](beam-annotations.json) were
deposited at `8ec71bc` before their assisted physical readings at
`bc7edde`. The M-drive rating includes a post-reference height analysis.
The [separate plan](WHEEL_HEIGHT.md) was committed at `d54f95e`. The
new height endpoint received a fresh test only in the rise study.
The complete timing menu, common pre-brake window and early captures
were all additional diagnostics after the preloaded comparison.
See [their purpose and limitations](UNUSED.md).

## Replay the paired model check

To check the receipts offline run `python -m checks.motion.after` from
a full clone. It checks ancestor order, source bytes and data identities
then re-creates the tables. The original motion archive contains 31
follow-up tables. The later rope predictions, their keys and exclusions
remain separate. Use `python -m forge investigate --out out/Inquiry`
to inspect them without running MuJoCo. Select a candidate model and
move the time slider into the gap. The camera reading disappears.
Neither virtual swap has recorded outcomes.

## Fresh simulation

These commands use the original full Linux simulator, the pinned
package versions, system Xvfb, a software OpenGL renderer and FFmpeg.
The [read-only workflow](../../.github/workflows/motion.yml) gives the
complete angle lists, settings, imports and stage commands. No hosted
code model is required. Set the following variables in the checkout
for camera stages.

```sh
export OPENBLAS_NUM_THREADS=1 MUJOCO_GL=glfw LIBGL_ALWAYS_SOFTWARE=1
python -m checks.motion.preload_gate --frame P88
xvfb-run -a python -m checks.motion.preload_test first --job 314
xvfb-run -a python -m checks.motion.preload_test retry --job 3140
python -m checks.motion.unused --angle 314
```

The first command re-evaluates the P88 reference menu. The next
two rerun the 31.4° first trials and the first half of that drawing's
matched restarts. The retry command requires **committed** first
decisions and uses those as its lock. Rerunning the first step does
not replace the public choices. The last command separately simulates
the previously absent times for this slope. Commands print a numerical
transport record alongside their human-readable diagnostics. A full
preload replay uses all six first and twelve retry jobs. Use
`checks.motion.preload_test.jobs("first")` and `jobs("retry")` to list
them. The number before the last digit of a retry job is the nominal
angle in tenths of a degree. The last digit selects settings 0–2 or
3–5. The original run records and unrounded post-goal centres are in
[preload-first.json](preload-first.json), [preload-retry.json](preload-retry.json)
and [preload-centres](preload-centres/).

Use these stage names with the same environment to reproduce other
acquisitions. Use `--help` for output options. The two-stage tests
must retain the first choices before evaluating fresh alternatives.

| Question | Upstream simulation stage | Offline calculation |
|---|---|---|
| Does a measured drawing change qualification? | `slope-gate`, `slope-first`, `slope-retry` | `python -m checks.motion.slope_report` |
| Would simply allowing earlier times work? | `clock-retro`, `clock-first`, `clock-retry` | `python -m checks.motion.clock_report` |
| Can a second marked point pair recover earlier motion? | `return-views` | `python -m checks.motion.return_report` |
| Does the tyre agree with a separate marker? | `beam-first`, `beam-retry` | `python -m checks.motion.passage_report` |
| Is the smallest tested wheel exchange worth it? | `mount-first`, `mount-reference`, `mount-retry` | `python -m checks.motion.passage_report` |
| Does a ruler save builds? | `rise-first`, `rise-retry` | `python -m checks.motion.rise_report` |
| Can a camera advance an installed brake? | `preload-gate`, `preload-first`, `preload-retry` | `python -m checks.motion.preload_report` |
| What useful times were skipped? | `unused`, `prefix`, `early` | `python -m checks.motion.unused`, `python -m checks.motion.prefix`, `python -m checks.motion.early` |
| Can the design checks pick a reliable build? | `commission-screen`, `commission-challenge` | `python -m checks.motion.commission_challenge` |

To reacquire the drawing tests with the Linux environment above, run
`xvfb-run -a python -m checks.motion.commission_bank screen --angle 278`
and use `challenge` in place of `screen` for the six additional settings.
Repeat with `224` and `306`. The challenge requires the locked choices.
For a panel outside this list use the [fresh drawing command](../../docs/commission.md#simulate-a-different-drawing).

A rerun can differ with CPU, decoder or rendering library. Preserve
the mismatch and the original evidence. The chronological checks,
posture measurements and counters can be reproduced without asking
two independent video encoders to produce the same bytes.
