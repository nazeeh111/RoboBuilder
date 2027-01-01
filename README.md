# RoboBuilder

**Turn a failed robot run into a specific change, or a reason to stop.** Open the
offline repair desk, compare the motion, inspect the part that might catch,
then save the motor proposal, parts to exchange and revised assembly order.
For a new robot, [measure a ramp and pick a build](docs/commission.md) or
[start with a task and a parts bin](#start-with-a-task-and-a-parts-bin).

[Download the repair desk](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/repair/RepairDesk.zip) · [Builder's guide](docs/repair.md) · [Use a wheel video](docs/wheel-camera.md) · [Results](study/motion/README.md) · [Reproduce](docs/reproduce.md)

**Want everything in one folder?** From a checkout run
`python3 -I checks/offline.py` and open `out/Offline/index.html`.
The [offline workshop](docs/reproduce.md#open-the-offline-workshop)
checks and unpacks all 16 downloads. You can inspect the assemblies,
retry comparisons and evidence without installing the simulator.

## Watch the same robot stop or fall

Unzip the desk, open **index.html** and choose **Wheel camera → P88 →
Read the restart**. The first run stopped short. The next one is faster.
Waiting for the original brake lets the robot roll off the far edge.
Reading the tyre as it arrives advances the brake by 300 ms. No parts
change. Drag the shared clock to watch both simulated outcomes.

![The same simulated restart. The first-film correction loses support before its brake and the camera stops the robot on the landing.](docs/figures/preload-pair.jpg)

On [two new layouts and six ramp drawings](study/motion/PRELOAD.md),
the camera rescued **26 of 38 simulated failures**, against 22 for
direct video correction and 16 for an unchanged repeat. All three
used zero rebuilds. The four extra wins over direct came from two
paired settings. The 95% interval includes a tie. Both the single-line
and the more conservative camera rescued the same 26.

**When is another timing edit a waste?** A [separate audit](study/motion/UNUSED.md)
checked every one of the five screened times on all 38 restarts.
No time held in the remaining 12. This result applies to this menu
and simulator. The audit is kept outside the controller.

| Open | What to try |
|---|---|
| [P88 kit](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/repair/P88.zip) | Inspect all 31 pieces in 3D. Replay the camera decision to advance from 3.05 to 2.75 s. |
| [P96 kit](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/repair/P96.zip) | On a slower restart, keep the original brake. The earlier time would stop short. |
| [B88 patch](builds/repair/LandingB88.zip) | Inspect an exact before-and-after motor edit. Raise the click error to ±3 pixels in the desk to see the measurement rejected. |
| [Wheel exchange](builds/repair/Joint-K88.zip) | Inspect the wheel paths, retained parts, revised assembly and independent stop review. |
| [All timing alternatives](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/repair/MotionStudy.zip) | Open `TimingAudit.html` for the complete table, including stuck runs and numerical failures. |

**What if the camera was right and the brake was still too late?**
Open **Approach.html** in [the study](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/repair/MotionStudy.zip).
Scrub the same restart under two schedules. Compare a timing miss,
a loose front joint and a [one-stud move](study/motion/APPROACH.md).
The screened camera rescued 53 of 92 simulated failures. Earlier
commands rescued 76, including 27 on programs that failed the stock
ramp. The [V96 player](builds/repair/V96.zip) withholds those commands.

![Compare the same simulated approach under a screened and an experimental brake](docs/figures/approach.jpg)

**Bench status** · All new repairs are dry comparisons. The historical
videos below test only the recorded builds. No new robot ran and no
physical transfer benefit is confirmed.

## Starting with parts and a ramp?

Open **Choose a build** in the same desk. Count the stock on hand.
Leave every plausible ramp checked. One rise measurement can separate
a stop, a fixed timer and a camera-controlled brake. Save the chosen
kit, drawing and parts check together. [Try a different panel](docs/commission.md)
with fresh simulation on Linux.

![A 218 mm reading selects P88 with a 2.75 second timer and shows the smallest stopping margin](docs/figures/choose.jpg)

The three design checks can be optimistic. On [new simulated settings](study/motion/COMMISSION.md)
the original choices met every stop criterion in **8 of 12 attempts**.
The camera on the same frames met them in **10 of 12**. Six more
assignments belonged to a drawing where the desk issued no plan.

## Two failures that look the same at first

![A failed first run in RoboBuilder, showing a later timer rejected because it loses support](docs/figures/repair.jpg)

In **Repair a run**, try **Deck 02** and **Deck 07**. They both read
short at frame 15. One stays
at 480 mm. The other peaks at 425 mm and rolls back 45 mm. Choose **Checked
menu only** to see why one proposes two longer rails and the other keeps
the robot untouched.

**Crossing the line can hide a fall.** Both proposed fixed timers crossed
in five full simulations apiece. They held the landing in only one and zero.
Select **Try a camera brake** to see a second, live measurement decide when to
brake. In a separate 16-setting simulation the camera held 16 times, the
original timer 11. Those times must be measured again on the next run.

**On unfamiliar chassis and obstacles**, the frozen clearance and timing
rule rescued [226 of 350 failed simulations](study/motion/README.md#transfer-to-new-frames-and-obstacles).
Direct video correction rescued 87. The new rule used 148 wheel exchanges
and wasted 23 of them. Direct correction used 160 and wasted 97. An
unconditional wheel strategy rescued two more runs at the cost of 12 more
exchanges. These are paired simulation results. **No new robot was operated.**

## What if the same robot slows down on its next run?

In **Time a retry**, select **Changed pace**. The first film suggests
a 2.75 s brake. Switch to **Watch every retry** and reveal the new
reading. This time the robot reaches the line six frames later. It needs
a 3.50 s command to hold in this simulation. Drag the shared clock to
see both outcomes. The chassis, ramp and restart conditions are identical.

![The same restart with the first-film timer and the fresh reading at 8.5 seconds](docs/figures/retry.jpg)

On [six new slopes](study/motion/WINDOW.md), reusing the original timer
rescued 26 of 76 failures. The first film alone rescued 51. Asking only
after a timeout rescued 61 with 25 fresh readings. Watching every retry
rescued **64 with 76 readings**, without a rebuild. The last three wins
all came from one setting. Move the cost slider in the desk to see what
a reading would have to cost to change the choice.

For an unmarked wheel on one of the five supported layouts, use
[Wheel camera](docs/wheel-camera.md). For other plain footage, use
**Measure motion**. Click two fixed points. Choose **Check this track**
to [find a doubtful match](study/motion/LOCATE.md) and inspect it
[backward from a later frame](study/motion/RETURN.md). Both traces stay
visible. The desk leaves missing positions empty.

| Start here | What you get |
|---|---|
| [Repair a failed run](docs/repair.md) | Import a side-view MP4 and the exact starting design. Calibrate two points. Inspect the camera track, equipment and proposed change. |
| [Build Ridge 96](builds/Ridge96.zip) | Checked parts, 3D instructions, insertion paths, command schedule and inspection plan. |
| [Replay a real discrepancy](#watch-a-discrepancy) | Match the authors’ simulation, recording and replacement to the correct designs. |
| [Inspect the repair decisions](builds/repair/MotionStudy.zip) | Per-method CSV, paired intervals and camera-brake checks. [Download hashes](builds/repair/SHA256SUMS) |

## Existing builds and physical evidence

Design a brick robot for an obstacle, check every piece, simulate the motor program and generate an offline assembly manual. When a real run disagrees with simulation, the controller can propose a different machine, change its prediction and motor timing, or ask for a measurement.

[Build Ridge 96](builds/Ridge96.zip) · [See the evidence](study/RESULTS.md) · [Individual attempts](study/trials/README.md) · [Reproduce the comparisons](docs/reproduce.md) · [Run a controlled trial](docs/field-guide.md)

| Ridge 96 | Drive installation |
|:---:|:---:|
| ![Assembled four-wheel Ridge 96 with its battery and IR receiver](docs/figures/ridge96.png) | ![Exposed two-motor frame showing the highlighted axle gear pairs](docs/figures/drive.png) |

**Recommended for unpowered inspection** · Ridge 96 with the 2.49 s brake. [The five-second check](study/harness/README.md#which-program-held-the-platform) changed the timing recommendation. All 48 screening runs earned crossing credit, but 14 lost wheel support or failed the rest check. This program alone passed all four screening settings and all four further checks. Its tightest final wheel-centre clearance was only 11.7 mm. A tyre can still overhang.

In a [separate simulation](study/harness/README.md#can-a-short-roll-predict-when-to-brake), measuring a half-second roll only when it was expected to help matched the strict stops of always measuring with half as many readings. One of 16 settings accounted for the entire gain over the fixed brake.

**No physical waste reduction has been demonstrated.** The four reserved obstacles have 35 matched gallery entries. Twelve simulated passes failed in the field. The authors also released individual recordings for 29 of these builds. Of those, 17 crossed on try zero and 20 crossed at least once.

[The untouched upstream self-test](study/reference/README.md) reproduced 8 of 10 historical verdicts. Bumps and Wall failed with released joints on two clean machines. The Bumps robot crossed in three recorded tries. Excluding both designs from historical selection left every Qwen3 policy’s solution count unchanged and added one failed attempt to each.

In [seven selected hardware-loop pairs](study/redesign/README.md), six authors’ replacements crossed on their first recorded try. None of the originals crossed on their second. Two replacement first tries are missing. The authors chose which failed robots to redesign.

On the same first choices, the [Qwen3 historical replay](study/archive-coder/README.md) solved 36 of 40 cases with fitted feedback, 35 with direct feedback, 37 with the upstream control and 39 with a simpler score hint. Eight tasks are repeated across five order seeds. In a [separate virtual coding study](study/RESULTS.md#matched-local-coding-model), the active controller saved seven failed attempts but wasted 14 more chassis. No parameter change was promoted.

[The follow-up](study/rescue/README.md) isolated the cost of asking for another measurement. Conditional retry solved 28 of 60 simulated cases with readings and 28 without. Sensing added 11 unsuccessful chassis. The viewer shows how a correct reading removed a working design from consideration.

## Run the full loop without hardware

Use Python 3.12 with NumPy, imageio-ffmpeg and a C++17 compiler as described [below](#rebuild-and-replay). Run one command, then open **out/overrun/index.html**.

```sh
python -m forge lab --scene overrun --out out/overrun
```

The lab filters the available parts, verifies the ranked program, builds the manual, simulates a delayed drive and decodes a synthetic camera recording. It then retimes the motor program and tests the second package. Drag the time slider to compare the overshoot with the contained stop. [Try a failed redesign or a measurement](docs/lab.md)

For a single offline folder with all four build guides, four interactive replays and a numerical evidence viewer, run the following and open **out/Workbench/index.html**.

```sh
python -m forge workbench --out out/Workbench --zip out/RoboBuilder.zip
```

Only synthetic clips are bundled. The [source gallery option](#watch-a-discrepancy) is separate. On newly reserved shorter platforms the [two-model rule](study/agreement/README.md) matched a simpler controller's 17 solves with 26 fewer synthetic trials. Both wasted 43 chassis. [Which claims still need a bench](docs/transfer.md)

In the workbench, open **Compare the two MuJoCo runs**. Both programs received crossing credit under extra supply and delay. In the [original camera and motor records](study/harness/README.md), one run ended at the platform edge before its brake. Check the stopping endpoint separately.

## Pick a build

| Package | Robot | Official simulation | Physical status |
|---|---|---|---|
| [Ridge 96](builds/Ridge96.zip) | 29 stock pieces, two L motors, 379.89 g. Brake at 2.49 s. | Ramp 1, 2.37 s | New motor program. Untested. |
| [Ridge 112](builds/Ridge112.zip) | Longer wheelbase, 16-stud beams, 29 stock pieces | Ramp 1, 2.42 s | New layout and program. Untested. |
| [Rope retest](builds/RopeRetest.zip) | 176 stock pieces including two chains. Exact author redesign. | Rope 1, 5.099 s | The authors recorded three crossings. This reproduction is dry only. |
| [Star 8](builds/Star8.zip) | 57 stock pieces and four printed eight-spoke rotors, 739 g | Steps 3, 11.87 s | Historical design. Fit review required. Dry run only. |

Times are plain runs. All four packages passed the original judge with the stock inventory, current assembly limits, 1 mm lateral offset and a 50 ms delay to commands after launch. These checks do not certify assembly access, electrical loading or safe stopping on a real board. An authorized operator with a controlled bench is required.

Unzip a package and open **viewer.html**. Rotate the actual part geometry, highlight new pieces, slide a Ridge part along its screened insertion path, inspect positions, see the wiring and print the instructions. The archive also includes design and motor JSON, the pick list, assembly and test documents, scoped firmware, a dry-by-default player, evidence and file hashes. No browser server or model is needed.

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
python -m forge attempts
python -m forge report
```

To test the player without a device, run `python checks/bridge.py`. The [host test](docs/reproduce.md#test-the-controller-without-a-device) compiles the original bridge parser and checks the emitted motor frames against each schedule.

For the complete recorded comparison suite run `python checks/reproduce.py --out out/verified`. It checks the matched builds, calls, motion measurements, costs and intervals. Open `out/verified/evidence.html` for the results or read `out/verified/verified.json` for the verification receipt.

From a full clone, `python checks/history.py` also [recomputes ten comparisons with the earlier decision code](docs/reproduce.md#recompute-with-the-original-decision-code). The code for each comparison receives only its recorded inputs and runs without its final report.

For a fresh three-trajectory simulation, install the full dependencies on Linux with `python -m pip install -e '.[test]'`, then add `--rerun` and choose a new output folder. The compact route verifies the exact recorded verdict against the submitted design bytes. It also compiles and runs the independent C++ stress test.

### Start with a task and a parts bin

```sh
python -m forge commission examples/landing.json --rise-mm 218 --out out/Fixed
python -m forge check-commission out/Fixed
python -m forge design examples/limited.json --out out/my-build
python -m forge screen examples/task.json --out out/candidate-search
python -m forge catalog examples/wall.json --screen-only --out out/wall
python -m forge catalog examples/stairs.json --with-print --out out/stairs
```

[The limited request](examples/limited.json) supplies only 29 pieces. Missing IDs mean zero. The planner must change the chassis to fit. Set `inventory` to `"upstream"` in a task object to use the complete released inventory. The compiler checks power, counts including chain links, assembly and command timing. A static or C++ screen alone never issues a verified package. An uncached design needs the official Linux installation.

The original course engine supports all ten obstacles. The new generator specializes in two-axle wheeled robots. A separate library mode searches the published mechanisms under current rules. Its [static survey](study/catalog-coverage.json) found a candidate at 24 of 30 levels. This is a feasibility screen, with no claim of 24 crossings. See [the design guide](docs/design.md) for the supported mechanisms, exceptions and print checks.

### Watch a discrepancy

[Download the offline investigation](https://github.com/nazeeh111/RoboBuilder/raw/main/study/cause/Investigation.zip)
and open `index.html`, or run `python -m forge investigate --out out/Inquiry`
from the checkout. Try **Cord tension × 0.60**, then **Motor
scale × 0.80 and friction × 2**. Both match the recorded crossing
counts. They give opposite predictions for a motor-only change.
[See the comparison on 23 other builds](study/cause/README.md) and
the missing measurement that prevents a diagnosis.

On the 22 paired predictions, a motor scaling change prevented 11
false passes while discarding nine actual crossings that the released
model predicted correctly. Leave out Steps in the viewer and the gain
reverses. The simulator keeps its original parameters.

To remeasure the actual film locally, use Node 22 or newer and FFmpeg
in addition to the smaller setup above.

```sh
python -m forge replay --gallery out/gallery --out out/rope.json
python -m forge report --gallery out/gallery --out out/evidence.html
python -m forge investigate --gallery out/gallery --out out/Decoded
```

These commands use the authors' pinned public [gallery repository](https://github.com/ghadinehme/robobuilder.github.io/tree/ce606cd11281edab7dc90966fa21b02cc3a639a4) for local viewing. Footage is not distributed here. The Sonnet rope design crossed in 5.639 simulated seconds but remained at the starting edge in the physical clip. The original design has three chains and fails today's two-loop rule. The [authors’ redesigned robot](examples/rope-retest.json) changed both drive and commands. The original failed three recorded tries and the redesign crossed three. The gallery sample is separate from the six numbered recordings. [The trial audit](study/trials/README.md) checks the exact program, video hashes and possible upstream exposure.

[The field guide](docs/field-guide.md) explains how to bind a new trial to its design, course and recording. A marker can supply timing. A human adjudicates the crossing. The policy can request better evidence or generate an untested follow-up for review. The trial commands never open a serial port. A [matched pilot tool](docs/pilot.md) can randomize test order, check independent grades and track missing trials and real costs.

## Inspect the two drives

| Insert the Ridge axle gear before the tyre | Authors’ rope redesign, two 33-link chains |
|:---:|:---:|
| ![Gear approaching along the axle](docs/figures/insertion.png) | ![Rope gantry with grey chain guides and visible drive gears](docs/figures/rope.png) |

The rope design passed the current official simulator. Its brake is scheduled well after crossing and its motor shaft can slide. The guide explains the unresolved checks. Keep the reference unpowered. A physical stop is a separate endpoint.

## What was preserved

This is an independent extension of [RoboBuilder](https://github.com/ghadinehme/RoboBuilder/tree/5d8ebfc07a7e99ed870d1777f53cd2ef59fec84a) by Ghadi Nehme, Dahyun Nam, Akshay Govind Srinivasan and Faez Ahmed. The [paper](https://arxiv.org/abs/2611.23855), [upstream commands](docs/usage.md), [benchmark rules](docs/benchmark.md) and [real course instructions](real_world/README.md) describe the source system. All 183 files in `robobuilder/` match the pinned source. New code lives in `forge/`, `native/` and `checks/`.

The [study plan](study/PROTOCOL.md) and [analysis lock](study/freeze.json) keep the held-out cases out of model fitting. The follow-ups retain the earlier negative results. **No new robot was physically built or operated.** See [sources and licenses](NOTICE.md) for MIT, BSD, CC BY 4.0 and font terms.
