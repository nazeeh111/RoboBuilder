# RoboBuilder

Design a brick robot for an obstacle, check every piece, simulate the motor program and generate an offline assembly manual. When a real run disagrees with simulation, the controller can propose a different machine, change its prediction and motor timing, or ask for a measurement.

[Build Ridge 96](builds/Ridge96.zip) · [See the evidence](study/RESULTS.md) · [Reproduce the comparisons](docs/reproduce.md) · [Run a controlled trial](docs/field-guide.md)

| Ridge 96 | Drive installation |
|:---:|:---:|
| ![Assembled four-wheel Ridge 96 with its battery and IR receiver](docs/figures/ridge96.png) | ![Exposed two-motor frame showing the highlighted axle gear pairs](docs/figures/drive.png) |

**Physical transfer remains open.** In a matched local coding-model experiment, all three policies solved 15 of 50 virtual cases. The experimental controller made fewer failed attempts but left more unsuccessful chassis. On the reserved historical clips, 12 of 35 simulated passes failed physically. The released simulator stays unchanged.

## Pick a build

| Package | Robot | Official simulation | Physical status |
|---|---|---|---|
| [Ridge 96](builds/Ridge96.zip) | 29 stock pieces, two L motors, 379.89 g. Recommended first ramp trial. | Ramp 1, 2.41 s | Modified motor program. Untested. |
| [Ridge 112](builds/Ridge112.zip) | Longer wheelbase, 16-stud beams, 29 stock pieces | Ramp 1, 2.42 s | New layout and program. Untested. |
| [Star 8](builds/Star8.zip) | 57 stock pieces and four printed eight-spoke rotors, 739 g | Steps 3, 11.87 s | Historical design. Fit review required. Dry run only. |

Times are plain runs. All three packages passed the original judge with the stock inventory, current assembly limits, 1 mm lateral offset and a 50 ms delay to commands after launch. These checks do not certify assembly access, electrical loading or safe stopping on a real board. An authorized operator with a controlled bench is required.

Unzip a package and open **viewer.html**. Rotate the actual part geometry, highlight new pieces, inspect positions, see the wiring and print the instructions. The archive also includes design and motor JSON, the pick list, assembly and test documents, scoped firmware, a dry-by-default player, evidence and file hashes. No browser server or model is needed.

## Rebuild and replay

Use a checkout with Python 3.12 and a C++17 compiler. Run commands at its root. The original Linux stack is pinned in [pyproject.toml](pyproject.toml). For stock packages, numerical evidence and recorded verdicts, the smaller setup below is sufficient.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install numpy==2.5.3 imageio-ffmpeg==0.6.0
python checks/pin.py
python -m forge build --out out/Ridge96 --zip out/Ridge96.zip
python -m forge verify out/Ridge96
python -m forge replay
python -m forge compare
python -m forge report
```

For a fresh three-trajectory simulation, install the full dependencies on Linux with `python -m pip install -e '.[test]'`, then add `--rerun` and choose a new output folder. The compact route verifies the exact recorded verdict against the submitted design bytes. It also compiles and runs the independent C++ stress test.

### Start with a task and a parts bin

```sh
python -m forge design examples/limited.json --out out/my-build
python -m forge screen examples/task.json --out out/candidate-search
python -m forge catalog examples/wall.json --screen-only --out out/wall
python -m forge catalog examples/stairs.json --with-print --out out/stairs
```

[The limited request](examples/limited.json) supplies only 29 pieces. Missing IDs mean zero. The planner must change the chassis to fit. Set `inventory` to `"upstream"` in a task object to use the complete released inventory. The compiler checks power, counts including chain links, assembly and command timing. A static or C++ screen alone never issues a verified package. An uncached design needs the official Linux installation.

The original course engine supports all ten obstacles. The new generator specializes in two-axle wheeled robots. A separate library mode searches the published mechanisms under current rules. Its [static survey](study/catalog-coverage.json) found a candidate at 24 of 30 levels. This is a feasibility screen, with no claim of 24 crossings. See [the design guide](docs/design.md) for the supported mechanisms, exceptions and print checks.

### Watch a discrepancy

```sh
python -m forge replay --gallery out/gallery --out out/rope.json
python -m forge report --gallery out/gallery --out out/evidence.html
```

These commands use the authors' pinned public [gallery repository](https://github.com/ghadinehme/robobuilder.github.io/tree/ce606cd11281edab7dc90966fa21b02cc3a639a4) for local viewing. Footage is not distributed here. The Sonnet rope design crossed in 5.639 simulated seconds but remained at the starting edge in the physical clip. The original design has three chains and fails today's two-loop rule. A different robot crossed in the authors' retest. The replay keeps both identities separate.

[The field guide](docs/field-guide.md) explains how to bind a new trial to its design, course and recording. A marker can supply timing. A human adjudicates the crossing. The policy can request better evidence or generate an untested follow-up for review. The trial commands never open a serial port.

## What was preserved

This is an independent extension of [RoboBuilder](https://github.com/ghadinehme/RoboBuilder/tree/5d8ebfc07a7e99ed870d1777f53cd2ef59fec84a) by Ghadi Nehme, Dahyun Nam, Akshay Govind Srinivasan and Faez Ahmed. The [paper](https://arxiv.org/abs/2611.23855), [upstream commands](docs/usage.md), [benchmark rules](docs/benchmark.md) and [real course instructions](real_world/README.md) describe the source system. All 183 files in `robobuilder/` match the pinned source. New code lives in `forge/`, `native/` and `checks/`.

The [study plan](study/PROTOCOL.md) and [analysis lock](study/freeze.json) keep the held-out cases out of model fitting. The follow-ups retain the earlier negative results. **No new robot was physically built or operated.** See [sources and licenses](NOTICE.md) for MIT, BSD, CC BY 4.0 and font terms.
