# Trial and feedback guide

No controlled bench is connected to this project. The planning, replay, comparison, measurement and package commands do not operate hardware. The standalone player opens a serial device only with explicit live options and an operator confirmation. Keep dry-only packages unpowered.

## Start with Ridge 96

Use `viewer.html`, `ASSEMBLY.md` and `inventory.csv` together. The two side beams are 14 studs long. Looking along the robot's positive X direction, the negative-Y side is its right side. Place both L motor sockets there. Each 8-tooth pinion drives a 24-tooth wheel gear. Both motors share the red A output on receiver channel 1. Output B stays at zero.

| Time from GO | Program | Bridge message |
|---:|---|---|
| 0.00 s | Full forward | `C 1 7 0` |
| 2.49 s | Request brake | `C 1 brake 0` |

The nominal task is a 460 × 304 mm board inclined at 30.02°, with a 233.6 mm rise. Set the frontmost point 25 mm before the obstacle datum. The official simulated crossing at 2.37 s occurred before the brake. Lower grip and lower motor output stalled the C++ model. The earlier 3.03 s schedule ran past the deck in the high-output, late-command case. This kit uses the [revised program](../study/harness/README.md#which-program-held-the-platform). Check for design prefix `1da71faf124d`. An older kit with prefix `f97332b3dfeb` is the comparison program. Do not adjust hardware speed from an edited gallery clip.

With the revised schedule, the smallest final wheel-centre clearance was 11.7 mm. A nominal 31.32 mm tyre radius allows about 20 mm of overhang. In the slow case, the final rear centre margin of 19.4 mm also allows tyre overhang. A [further test](../study/harness/README.md#can-a-short-roll-predict-when-to-brake) of 16 new simulator settings found one case with an estimated −21.33 mm front tyre margin. Wheel support and full-envelope clearance are separate tests. Hold the physical crossing if there is no demonstrated stopping margin for the entire machine. Never raise battery voltage to recreate the simulated multiplier.

Before considering powered work, verify the actual build, wiring, power source, IR link, retention and local containment with a qualified operator. Use a catch area and a physical disconnect that is reachable away from moving parts. Check the controlled-bench plan in `TEST.md`. The host test verifies IR encodings. An acknowledgement from the bridge cannot establish receiver delivery, traction or braking. The C++ model cannot rule out physical failure. See [the original course and bridge details](../real_world/README.md).

The motor player requires a complete bridge identification line. It checks
acknowledgements and drops stale power refreshes. On a missing response
after a full command it attempts to float the outputs once and closes.
After a partial write it closes without appending bytes to an incomplete
command. A software stop or serial reply cannot establish that the receiver
stopped. Isolate power independently on any communication fault. Record the
interruption and recheck the setup before a new attempt.

Copy the trial CSV outside the package. Leave all package files unchanged. Record the measured mass, surface, power, starting pose, outcome, exact clip hash and every interruption. Treat a hardware rebuild as a new build ID and a timing edit as a new program ID.

## Import a fresh trial

```sh
python -m forge trial out/Ridge96 work/try1.mp4 --out work/try1.json
```

The command checks the manifest and creates an **unscored** record. It rejects exact matches to the 237 gallery files and the 395 distinct source recordings in the trial tables. It also requires a decodable MP4. A digest cannot detect a transcoded clip, fabrication error or incorrect human attestation. Never enter gallery footage as a new physical trial. Retain the original clip and command timestamps. An authorized operator fills in these fields.

| Field | Meaning |
|---|---|
| `trial_id` | Unique immutable run identifier. Use a new one for any new attempt. |
| `new_capture` | True only for an original recording of this physical trial. |
| `operator_reviewed` | True after a human checks the build, clip and verdict. |
| `result` | `unknown`, `pass` or `fail`. Do not infer a pass from motion alone. |
| `fixed_camera` | True for an uncut, calibrated side view with a time reference. |
| `camera` | For a failure, use `blocked` before the crest, `short` for insufficient final travel, `long` for overrun, or `tip` for overturn. |
| `approach_frame` | At 8 samples per second from GO, the first time the tracked centre reaches the X = 200 mm line. Cap at 80 if it does not arrive in 10 s. |
| `motor_scale` | Measured no-load speed divided by nominal speed. Leave null unless measured. |
| `grip` | Estimated tyre and board traction coefficient on a matched sample. Leave null unless measured. |

Do not change the three hashes. Measurement accuracy and grip bin boundaries are experimental assumptions. They have not been validated on your materials.

```sh
python -m forge feedback out/Ridge96 work/try1.mp4 work/try1.json \
  --guard --out work/decision1
```

The standard policy uses the original 64-world prior. The optional `--guard` uses only settings that also failed the first program. It estimates whether buying a grip or speed reading could change the best next action. For an identical hardware configuration the controller reweights the simulator ensemble and can choose a new motor program. A change in beam spacing or gearing means a new build. The controller can also stop, request another measurement, or retain an adjudicated success. None of these actions overwrites the source simulator or sends a command.

If another reading is requested, keep the original trial ID and hashes. Supply only the measured value in an amended copy and write the decision to a new folder. A proposed `next/` package is simulation-only. Review its warnings, costs and eligibility before spending material. For a reduced inventory, pass the original `--task` file. Feedback recommendations are restricted to supported ramp L1 variants. Blank or ambiguous evidence cannot advance the trial.

For the [two-model policy](../study/agreement/README.md) select `--agreement` instead of `--guard`. It compares the conditional success estimates of the original planar and 3D development banks, taking the lower estimate. Both models must justify a reading. To disable paid diagnostics, add `--no-reading` to either policy. A missing or unusable camera recording still leads to a request for usable evidence. These are experimental forecasts. No automatic promotion to the official simulator takes place. Do not use a synthetic lab forecast to score field data.

## Optional marker timing

Use a single isolated red fiducial at the tracked centre, clear of red backgrounds and occlusions. Record its position and added mass. Set the horizontal reference line with a fixed, calibrated side camera at the travel plane. The input uses a fraction of the image width measured from the left. The example below is illustrative. Replace it with the actual line and GO timestamp.

```json
{"go_s": 0.5, "x_200_fraction": 0.49, "direction": "right"}
```

Add `--calibration work/markers.json` to the feedback command. FFmpeg samples at 8 Hz and 320 × 180. The tracker reports a crossing bracket or requests another reading for ambiguous, missing, reversed or discontinuous motion. A manual crossing more than one frame away is an error. The tracker does not infer task success. Exercise the measurement path without a robot using `python checks/observations.py out/Ridge96` and an FFmpeg build with libx264.

## Falsify a correction

A failed trial with adequate evidence can produce `forecast.json`. This file contains an unmodified and a reweighted prediction for each remaining allowed program. The single-model policies include weights over operating conditions. Agreement mode records separate forecasts from each engine. Record its printed fingerprint **before** observing the new run. Put the file and fingerprint in your independent trial log. A fingerprint binds content but cannot prove when a file was created.

Use a new, physically independent chassis from the other supported wheelbase, on the same measured course, and preselect its exact program. Create and adjudicate its record as above. Then compare the earlier forecast against the new observation.

```sh
python -m forge score-forecast work/decision1/forecast.json out/Ridge112 \
  work/try2.mp4 work/try2.json --fingerprint "$RECORDED_FINGERPRINT" \
  --out work/independent-score.json
```

The scorer checks the original fingerprint, regenerates its prediction, and rejects the same trial, same clip, same hardware or a different nominal course. A negative Brier change means a lower squared probability error for this observation. One result cannot validate a causal mechanism. The software never promotes a parameter change automatically.

## Compare multiple controllers on later builds

[Register a matched pilot](pilot.md) to lock a common first kit and equal limits, randomize arm order within each physical setup, reconcile separate observer grades and count actual labor, money and failed assemblies. The included example allocates eight pending slots and cannot accept outcomes. This is a separate prospective protocol. It does not change the historical or virtual studies.

## Evidence still needed

1. Verify the Ridge 96 and 112 mechanical sequence, gearing, battery placement, receiver stack, axle retention and five-second stop on the measured board. Test the full schedule and both starting and timing perturbations.
2. Print a Star 8 test part, establish as-built mass, stiffness, bore fit, support removal and spoke clearance, then address motor shaft retention and lead reach. Rejudge all modifications. The included reference is restricted to inspection and dry runs.
3. The two-loop rope retest is a historical dry reference. Verify the chain fit, drive retention, battery supports, line alignment, sag under load and stopping margin on a separately authorized, contained rig. The authors’ crossings do not verify this reproduction.
4. Compare independent, newly built robots with the same coding model, materials, timing, operator limits and assigned budgets. Randomize trial order within course and use blinded video adjudication. Keep unsuccessful designs, early stops, retakes and countable chassis separate.
5. Check the predictive update on later builds excluded from fitting, including failures that resemble both low grip and low power. Charge measurements and extra waiting. Measure true assembly hours, printing, parts consumed and intervention costs.
6. Estimate outcomes across independent course setups and designs. Five trials on the same machine help quantify repeatability. They do not provide five independent designs.
