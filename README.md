# RoboBuilder

**A failed motion can tell you which part to change. It can also leave two different repairs looking equally good.** RoboBuilder takes a task, a parts list and a failed run. It searches for a mechanical change and a motor program that work across competing explanations. If another measurement could change the build, it tells you where to measure.

[**Download the offline demo and both build kits**](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/JointLab.zip) · [Use your own recording](docs/joint.md) · [Obstacle-course robots](WORKSHOP.md) · [Results and reproduction](study/joint/README.md)

Unzip and open **index.html**. No server or installation. The new mechanisms have been tested in simulation only. The **Recorded trials** view contains separate predictions on physical servo experiments.

## One stall, one gauge reading, two different machines

A 390 g load stalls near 38°. The arm must hold 81°. A workpiece beyond the stall could resist the arm, but nothing in the video shows how strongly. Even the measured resistance at 65° is identical in these two cases.

1. Open **Same reading**. Play the failed motion and inspect the spread of predicted responses.
2. Reveal **1 · Late**. The first design misses its hold by 4.62° in Box2D and 4.75° in MuJoCo. The allowed error is 3°.
3. Switch to **2 · Late**. The designer paired springs with complementary torque curves and changed the command. Both engines now hold within 0.48°. Try the early contact too.

[![Simulated failed lift and automatically designed spring layout with the target and motion forecasts](docs/figures/joint.jpg)](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/JointLab.zip)

The difficult part was finding the failure of the first solution. A reviewer found a drive fit that the cheaper search had dropped. The revised planner tests the proposed mechanism against the other compatible fits and the edges of the gauge uncertainty. A failing combination becomes a concrete example to design against. [See how the two loads can be indistinguishable](study/joint/FRONTIER.md).

## Does it help on new machines?

**Simulation.** We filed the [commands](https://github.com/nazeeh111/RoboBuilder/commit/8f82482e1190605f24cd0409451347e9c905fccf) before grading 48 failures on 24 newly sampled machines. Box2D and MuJoCo returned the same counts on the same assignments. Each rule received the same observations and gauge opportunity. The release spends more compute when the first design fails.

| Rule | Rescued | Failed rebuilds | Stopped | Spring limit failures |
|---|---:|---:|---:|---:|
| Initial joint planner | 12 | 5 | 31 | 2 |
| Wider checks and a new design search | 27 | 3 | 18 | 1 |
| Reject tight spring margins | 7 | 0 | 41 | 0 |
| **Release · search within the force rating** | **24** | **2** | **22** | **0** |

The rescue difference from the initial planner was **+25 percentage points** with a paired 95% interval of +6.2 to +43.8. The interval for wasted rebuilds includes zero. In a [separate comparison with the same trajectory cap](study/joint/FINAL.md), pairing springs by their torque curves rescued 25 runs against 18 for another run of the original optimizer. It wasted six rebuilds against four. [Final scores and limits](study/joint/RELEASE.md)

**Physical recordings.** We [filed predictions](https://github.com/nazeeh111/RoboBuilder/commit/a32b08e4187c56374a690c9858e35e2299d1e004) for 179 changed servo settings on 21 held setups. Mean angle error was 0.96° and 0.82° on two splits. A simpler friction model won the second split. Choosing the highest proportional gain tied our predictor on recoveries, **28 of 44** initial misses. The original experimenters executed those changes. Physical savings and transfer of the generated hardware remain unverified. [Inspect all errors](study/joint/RECORDED.md)

## Rebuild and replay

Use Python 3.12 and a C++17 compiler on macOS or Linux. The default path runs locally on a CPU. The example trace is a noisy simulated recording.

```sh
git clone https://github.com/nazeeh111/RoboBuilder.git
cd RoboBuilder
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install numpy==2.5.3 imageio-ffmpeg==0.6.0
python -m forge.joint design examples/joint/lift.json --trace examples/joint/stall.csv --out out/Lift
python -m forge.joint verify out/Lift
```

Open `out/Lift/Start.md`. The kit contains checked inventory, revised assembly, full-size PDF, SVG and DXF centre templates, a 100 Hz program, an offline player and a test plan. It assumes a rated existing fixture. No hardware driver is connected.

```sh
# Recover motion from the rendered MP4
python -m forge.joint design examples/joint/lift.json --video examples/joint/lift.mp4 \
  --camera examples/joint/camera.json --out out/Video

# Regenerate the entire interactive demo and review both sets of commands
python -m checks.joint.release
python -m checks.joint.tolerance --rebuild
```

## Building a robot for an obstacle course?

The [robot workshop](WORKSHOP.md) covers the full task-to-build loop, 3D assemblies, printer files, motor schedules and video-guided repairs. [Compare the two deck stalls](study/motion/README.md#what-separated-the-two-requested-examples) or [inspect the strongest simple baselines](study/RESULTS.md).

```sh
python -m forge build --out out/Ridge96 --zip out/Ridge96.zip
python -m forge verify out/Ridge96
python -m forge replay
```

## Lineage

[Upstream RoboBuilder](https://github.com/ghadinehme/RoboBuilder) by Ghadi Nehme, Dahyun Nam, Akshay Govind Srinivasan and Faez Ahmed supplies the robot kit, coding-agent workflow, simulator and historical evidence. [Paper](https://arxiv.org/abs/2611.23855) · [Reproduction guide](docs/reproduce.md) · [Upstream licenses](NOTICE.md) · [Joint study credits](study/joint/CREDIT.md)

This extension adds the failure-driven design tools under `forge/`, native search and independent evaluations. The joint planner is scoped to one vertical hinge with a known drawing. The upstream package remains pinned. Run `python checks/pin.py` to check it.
