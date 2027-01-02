# Evidence for mechanical redesign

[Open the lab](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/JointLab.zip) · [Engineering guide](../../docs/joint.md) · [Prior art and data audit](FRONTIER.md) · [Obstacle-course evidence](../RESULTS.md)

The contribution is a way to **challenge a build using a load the original robot never reached**. It combines a torque feasibility test, a price for information, joint mechanism and command search, and a second design attempt when the first answer fails a counterexample. The system needs a drawing and a credible range of possible workpiece behavior. A single view cannot identify hidden loads.

## What changed the engineering decision?

| Evaluation | Evidence | Outcome |
|---|---|---|
| [Physical forecasts](RECORDED.md) | 179 recorded changes on 21 held setups | Direction and angle forecasts were useful. The highest-gain rule matched 28 recoveries. A simple friction model won one split. |
| [Original design study](RESULTS.md) | 108 simulated failures, 36 new machines, 16 methods | Asking selectively matched 53 rescues from reading every workpiece, using 60 readings instead of 96. Full readings wasted one fewer build. |
| [Attempt to falsify the gauge](REVIEW.md) | 48 simulated failures on a fresh 24 machines | Two different contact locations can give the very same reading. Wider checks fixed a development failure but dropped from 12 rescues to 10 with the adaptive gauge. |
| [Generate alternatives after rejection](FINAL.md) | Next 24 machines, 48 failures | Matching spring curves rescued 25 vs 18 under the same new trajectory ceiling as a randomized restart. It took more analytic work and wasted two more builds. |
| [Force-aware release](RELEASE.md) | Last 24 machines, 48 failures | 24 rescues, two wasted builds and no force violations. The less conservative search had 27 rescues and one force violation. |

These are successive draws, **never additive evidence for a single frozen policy**. The research question changed after failures. We adjusted the next method after inspecting the previous split. All use the same simulator family. Wasted rebuilds and false passes remain uncertain. [Phone-video checks](VIDEO.md) have no independent encoder.

## How the design is produced

1. [Fit](../../forge/joint/evidence.py) effective servo, load offset, contact or drive fade models to the observed attempt. Retain models with small error that disagree about the effort required for the goal. Parameters need not identify the causal defect.
2. [Bound holding effort](../../forge/joint/limits.py) by integrating the torque balance over the full hold. Even the most favorable dry friction, damping, bias and change in momentum may leave a positive shortage. That rules out a software-only solution **for that model**. The second test concerns exact tracking with a memoryless assist and the original inertia. It is not a proof about approximate motion or added mass.
3. A [stock-constrained search](../../forge/joint/hardware.py) samples moving and fixed eye coordinates. It uses arc extrema for extension, tension, hub, post and payload clearances. The two spring planes have a sampled separation bound using maximum travel between samples. Pairs pay both kit costs and cannot reuse unavailable parts. A raised bridge can move the line of action over the axle. These are interface tests on an idealized fixture.
4. The [optimizer](../../forge/joint/design.py) inverts the required joint effort, synthesizes gains, smooth timing changes and setpoints, then updates them using simulated tracking residuals. Programs may apply bounded position corrections using the previous shaft reading. No judge trajectory enters that update. Cost is secondary to passing the modeled goals and minimizing added springs among evaluated choices.
5. [Price a reading](../../forge/joint/choice.py) by how it changes the least costly decision, including an option to stop. The discrete prior and gauge prices are declared assumptions. The independent reading is a simulated instrument, separate from the loaded test. The gauge policy uses two representative free-stroke drives for speed. Its expected value is computed before later checks.
6. [Challenge the choice](../../forge/joint/challenge.py) against every retained compatible free-stroke drive and sampled workpieces consistent with the reading. For resisting torque `max(0, k × angle − b)`, `k` is stiffness and `b` is stiffness times the engagement angle. Gauge bounds restrict those two parameters. The review tests boundaries and interior points. It cannot certify every possible continuous load.
7. [Search again](../../forge/joint/rescue.py) after a stop. At 41 motion samples compute the assistance range each model can tolerate. Subtract each inner spring's torque curve from the desired assistance. Find complementary outer springs by vectorized distances to those residual curves. This avoids simulating every pair. Generate controls on diverse hard models and recheck finalists on the larger set. [Reopen the search](../../forge/joint/rating.py) with an adjusted force rating if manufacturing variation could exceed it. Stop if no proposal survives.

## Reproduce

Run from a [checkout](../../README.md#rebuild-and-replay). These commands need only the local inputs, Python 3.12, NumPy and C++17. The first four read precomputed scores. The last rebuilds the 48 final decisions from the motion and requested readings, including files and rejected outputs. Agreement across platforms is checked to a tolerance of 0.0000001 for commands and gains.

```sh
python -m checks.joint.reproduce
python -m checks.joint.results
python -m checks.joint.comparison
python -m checks.joint.tolerance
python -m checks.joint.tolerance --rebuild --workers 4
python -m unittest checks.test_joint checks.test_joint_lab checks.test_joint_fabricate
```

[Replay forecasts from the physical archives](RECORDED.md#reproduce). To run **fresh simulation** of filed controls use the pinned engines. Set `BOX2D` to a clean checkout if it is already available. The grader builds Box2D from source locally. The official MuJoCo Python wheel is only required for the 3D check.

```sh
git clone --depth 1 --branch v2.4.1 https://github.com/erincatto/box2d.git out/box2d
python -m pip install mujoco==3.12.0
for engine in box mj; do
  python -m checks.joint.judge "$engine" --out "out/${engine}10.json"
  python -m checks.joint.judge "$engine" --steps 20 --out "out/${engine}20.json"
  python -m checks.joint.unseen "$engine" study/joint --out "out/review-$engine.json"
  python -m checks.joint.refinement "$engine" study/joint/refinement --out "out/final-$engine.json"
  python -m checks.joint.refinement "$engine" study/joint/tolerance --ratings --out "out/rated-$engine.json"
done
```

Keep the contents of `sealed.json` or `worlds.json` outside the design input. To regenerate the four proposal archives in new folders, run the following separately from the judges. World generation uses Box2D. Work times and floating-point hash receipts depend on host and version.

```sh
python -m checks.joint.reserve draw out/one --seed $(python -c 'import json;print(json.load(open("study/joint/sealed.json"))["seed"])')
python -m checks.joint.reserve plan out/one --workers 4
python -m checks.joint.unseen draw out/two --seed $(python -c 'import json;print(json.load(open("study/joint/worlds.json"))["seed"])')
python -m checks.joint.unseen file out/two --workers 4
python -m checks.joint.refinement draw out/three --seed $(python -c 'import json;print(json.load(open("study/joint/refinement/worlds.json"))["seed"])')
python -m checks.joint.refinement file out/three --workers 4
python -m checks.joint.refinement draw out/four --seed $(python -c 'import json;print(json.load(open("study/joint/tolerance/worlds.json"))["seed"])')
python -m checks.joint.refinement file out/four --ratings --workers 4
```

### Audit boundary

The first [planner](../../checks/joint/file_plans.py) is staged in a separate source tree with an allowlist of modules, first observations and no evaluator. Its branch table covers the finite measurement cells. The later studies [file requests](../../checks/joint/unseen.py) before computing replies, then provide a reply for each test condition. The planning functions receive a task, calibration and allowed readings. They do not use outcome scores. The harness knows the worlds. File and process separation protects against ordinary accidental leakage. It is not a sealed external evaluation. In particular the later planning code shares a repository with the judges. All observations and generator seeds are now public.

Commands were committed before grading for the [first](https://github.com/nazeeh111/RoboBuilder/commit/40bb6c944c77562f1d0a64e52787a1cbe7c1f8f6), [second](https://github.com/nazeeh111/RoboBuilder/commit/60351d0958c34c6ce930fbbe6149dd71b071db8e), [third](https://github.com/nazeeh111/RoboBuilder/commit/f9129c454b7abe4c73c063df028b11da4972f05f) and [final](https://github.com/nazeeh111/RoboBuilder/commit/8f82482e1190605f24cd0409451347e9c905fccf) draws. The [judges](../../checks/joint/world.py) use different integrators and contact solvers but share settings, task scoring, related drive assumptions and an interface for the controller. Agreement is correlated. Some extremely similar before-contact examples are by construction. No proprietary coding model was called for the joint study. See the [older matched coding comparisons](../RESULTS.md) for the obstacle-course agents.

### CPU performance

`python -m checks.joint.bench` warms the compiler and times the actual press decision three times per thread count. In a [Linux run](https://github.com/nazeeh111/RoboBuilder/actions/runs/53220658301) the 9,199 simulated trajectories produced the same command with one and four workers. Median time through release was 0.712 s and 0.377 s respectively, excluding video decode, compilation and file export. Initial search took 0.207 s and 0.141 s. The CPU kernel batches integration, while geometry uses vectorized clearance and force calculations. No GPU speedup was measured.
