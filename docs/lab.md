# Try the feedback loop without hardware

Run these commands at the repository root after the [small installation](../README.md#rebuild-and-replay).
Use a new destination each time.

```sh
python -m forge lab --scene overrun --out out/overrun
python -m forge lab --scene slip --out out/slip
python -m forge lab --scene load --out out/load
python -m forge lab --scene load --agreement --out out/agreement
python -m forge lab --task examples/limited.json --out out/restricted
```

Open `index.html` inside any result. The time slider moves both clips from
the same GO signal. The red dot is the simulated centre of mass. The ramp
foot is at X = 0, the vertical stripe at X = 200 mm. The grey floor and
plateau are drawn from the same surface segments that enter the C++ solver.
The chart uses the marker tracks measured after encoding and decoding.
Open the linked first or follow-up program to see its own assembly guide.

## Follow the same two programs into MuJoCo

Generate the [workbench](reproduce.md#one-portable-package). Open
`cameras/index.html` in the extracted folder. Choose the follow camera
or side view. Select a motor event to jump to the corresponding time on
both recordings. Under extra supply and late commands the original clip
ends near the platform edge. The revised clip continues through the final
hold period. The upstream goal test can credit a crossing after the robot
leaves the goal. See the [original output audit](../study/harness/README.md).

## What happens in one run

1. Filter twelve recorded, officially accepted ramp programs by stock,
   mass, piece ceiling and exclusions. Choose a starting program by
   simulated robustness, speed or mass. For equal robustness prefer lower
   mass, then a shorter nominal crossing. This library step reads fixed
   data. The broader `forge design` command generates new candidates
   under the task budget.
2. Compile the selected design from the parts and program template. Check
   the official verdict against the complete program and exact course.
   Reject unstable numerical integration. Verify the installation paths
   and create the first assembly and dry-run instructions.
3. Apply a hidden change to power, traction or timing in the C++ rig.
   Render a labelled 8 Hz MP4. Read the marker with the same tracker used
   for a real side view. The simulator provides the task outcome and tip
   flag. Marker position provides the approach time and remaining cues.
4. Reveal only a failed program, measured cue and arrival frame to the
   decision rule. It can stop, choose a program on the original machine,
   change the wheelbase, or buy one synthetic grip or speed reading.
   The demo returns the simulated quantity exactly when requested. In
   the comparison experiments the instrument is noisy.
5. Save the forecast and proposed program before running any follow-up.
   Rebuild that exact package and repeat the trial with the same condition.
   Success and stopping in this rig are synthetic.

The automatic lab start reproduces the earlier ranking on the C++ prior. It deliberately starts with `d4` for the full bin. The final default build uses the retimed `d0`. Repeat the illustrated first program with `--variant ridge96-prior` or start from the revised kit with `--variant ridge96`.

The default demonstration uses the conditional controller. Try
`--agreement` for the fitted cross-model policy or `--no-reading` to turn
off additional sensing. Force a start with `--variant ridge96`,
`--variant ridge112` or `--variant original`. The full search space is
deliberately separate from this compact decision bank. An unsupported
machine needs new characterization.

## Expected examples on the full reference inventory

| Scene | Hidden change | Typical conditional decision | What to look for |
|---|---|---|---|
| `nominal` | None | Retain | No follow-up or reading |
| `overrun` | 11% more output and 100 ms delay | Retain chassis, change program | Both programs crossed in the official simulator. The first ran beyond the reduced model's deck and the second held. |
| `slip` | Grip .64 | Ask for grip, then stop | Testing another robot has negative expected utility under these assumptions. |
| `load` | Grip .94, output .82, delay 20 ms | Ask for grip, then try 112 mm | The attempted replacement also stalls. |
| `weak` | Output .82 | Inspect the proposal | Motor and contact failures can produce similar short runs. |

These were selected to exercise code paths. Do not count them as a
random sample, a validation study or actual physical trials. The GUI
reports a confidence-weighted forecast only as a model output. A cost
unit is an experimental assumption.

## Keep the records separate

* `selection.json` records the available programs and pre-build scores.
  `inventory.json` contains the supplied counts.
* `first/` and any `next/` directory are self-contained build packages.
  Open `viewer.html` in each folder. The lab itself cannot trigger hardware.
* `first-SIM.mp4` and any `next-SIM.mp4` are generated footage marked
  synthetic. The field importer checks the embedded origin marker.
  Removing or transcoding a clip can defeat a file-level origin check.
* `proposal.json` stores the source clip digest and proposed action before
  the next test. `forecast.json` describes the reweighted ensemble when
  a qualified failure is available. The scorer rejects lab forecasts as
  evidence for physical correction.
* `lab.json` binds actions, camera tracks, selected programs, positions,
  trial costs and the synthetic operating conditions. It carries zero
  physical trials and no physical success label.

The encoder must provide libx264. The packaged FFmpeg in imageio-ffmpeg
can supply it on supported systems. Set `RB_ENCODER` and `RB_FFMPEG` to
absolute executable paths for separate encoder and decoder builds.
No video service is contacted.
