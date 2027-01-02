# Redesign one loaded joint

Use this when a position-controlled link cannot complete its motion. You need its geometry, an estimate of drive response, the command and either logged shaft angles or a calibrated side view. The output is a dry proposal. A drawing or an apparent stall alone cannot establish available torque.

[Offline example](https://github.com/nazeeh111/RoboBuilder/raw/main/builds/JointLab.zip) · [Input drawing](../examples/joint/lift.json) · [CSV](../examples/joint/stall.csv) · [Calibration](../examples/joint/camera.json) · [Source](../forge/joint)

## Make a decision

Run from the repository root after the [small installation](../README.md#rebuild-and-replay). Each output folder must be new. Try the wider load range on the same motion.

```sh
python -m forge.joint design examples/joint/press.json \
  --trace examples/joint/stall.csv --out out/Question
```

Read `Start.md`. The first motion never reached the contact zone. The planner compares four locations, pricing the remaining choices with and without an additional reading. On this example it asks for the workpiece resisting torque at 65°. The cost model uses half the full price for setup and the remainder in proportion to travel beyond the first possible contact. The answer below belongs to the simulated example.

```sh
python -m forge.joint design examples/joint/press.json \
  --trace examples/joint/stall.csv --gauge 65 0.085714 \
  --out out/Press --zip out/Press.zip
python -m forge.joint verify out/Press
python -I out/Press/Player.py > out/issued.csv
```

The first candidate uses one E72. The review finds a compatible contact near 58.57° with enough resistance to break the hold. The released plan uses an E40 at (80, 68) mm and an E72 at (−14, 100) mm, with moving eyes 42 and 62 mm from the shaft. Check both the 16 and 30 mm planes and the bridge clearance. The kit costs 19 units, plus 1.5 for the reading. In the example the two-spring alternative already existed in the search. New programs are synthesized only if the screened choices run out or a force rating binds.

| Status in `Decision.json` | Meaning |
|---|---|
| `keep` | The installed command passed the modeled constraints. Review any discrepancy with the observed failure. |
| `program` | Review the new gains and reference. The proposal uses no new parts. |
| `rebuild` | Read `Assembly.md`, `Inventory.json` and `Test-plan.md`. Print `Templates.pdf` at actual size and check the scale. |
| `measure` | Supply the requested independent reading. On a free stroke the tool can instead request one existing trace matching `Probe.csv` via `--extra`. |
| `stop` | The evidence or candidate set did not support a change. See the specific reason and any torque bound in `Start.md`. |

A measurement request and a stop withhold the motor file. Use `--no-query` if a reading cannot be obtained. Free-stroke queries are priced at 3.5%, 4.7% and 5.9% of the modeled miss cost. Only the requested motion can be used. A mismatch rejects the reply. No unmeasured workpiece state is inferred from a second identical failure. Probes are hypothetical reference motions for matching records, never instructions to operate equipment.

## Describe your mechanism

Copy the [example drawing](../examples/joint/lift.json). Use measured values for your fixture. The [parser](../forge/joint/task.py) rejects unknown fields, duplicate part codes, inconsistent timing and invalid ranges.

* `link` is a rigid, uniform arm plus a payload, in mm and grams. Payload inertia is about its own centre in kg·m². The shaft is at the origin. Looking at the spring side, zero points down. Positive rotation swings right. Fixture X is right and Y is up.
* `servo.nominal` uses SI units. Set reflected rotor inertia, torque per position error per P unit, damping per speed per D unit, torque limit, viscous drag, dry friction, delay, velocity filter time, deadband, dimensionless load drag, signed bias torque, encoder offset and back EMF damping. The last damping and ordinary viscous damping are confounded in a position trace. Treat fits as response models. Give the actual gain, travel, command and rate limits. Enable `readback_100hz` only if shaft feedback is available. The commanded values are position setpoints in radians internally.
* `motion_s_deg` is time in seconds and shaft angle in degrees. Use a zero-time start, 10 ms ticks, at least 120 ms per segment and a final constant hold of at least 250 ms. Smooth quintic moves connect the knots. The goal specifies mean and peak error, final hold error and final speed. All goals stay fixed during search.
* `fixture` specifies the host width, height, mounting pitch, moving-eye interval, free depth, kit stock and prices. Each kit supplies one fixed and one moving post, retaining hardware and a 2.5 g moving fitting. Optional `bridge` allows one outer spring to pass over a sufficiently short shaft. Its additional mass and price count. Springs are ideal linear extension elements with negligible preload and mass. Enter unloaded length, stiffness, allowable travel, maximum force, stock count and price. An unknown host needs independent clearance and strength checks.
* Optional `workpiece` means a separate load beyond the observed stroke, modeled as a unilateral linear restoring torque. Specify the earliest and latest possible onset in travel order, maximum resistance at the target, measurement error, full reading price and miss cost in common task units. Omit this object for a free stroke. If the original stroke reached this range, the uncontacted calibration assumption fails.

## Supply observations

Use a UTF-8 CSV headed `t_s,command_deg,angle_deg` at exactly 100 Hz including both end points. Leave unknown shaft positions blank. Supply the first position, at least 65% of all positions and 65% of the final hold. The unassisted arm starts at rest. `--noise` is angular resolution in degrees, default 0.23 for logs and 0.55 for video.

For a fixed square-pixel MP4, calibrate `pivot` and `point` as fractions of the displayed width and height from the upper left. Choose a high-contrast feature on the arm that stays visible at a fixed radius. Enter its known shaft angle at `go_s`. Direction +1 means a hanging point moves right as shaft angle increases. `patch_fraction` is the template half-width relative to the longer side. Cover the task plus an extra frame. Supply `--commands path.json` as an array of setpoints in degrees at 100 Hz for an actual run. Omitting it assumes the initial rate-limited task reference. Never use that default if the installed command differed.

The tracker rotates the initial patch, searches a thin annulus and rejects weak, ambiguous or persistently displaced matches. The goal waveform is never passed to the tracker. Tracking in 2D can miss out-of-plane motion, camera shake, flex and missed frames. Review `Camera.json` and `Diagnosis.csv`. Verification replays saved measurements and checks all generated bytes on the same platform. Repeat acquisition from the original clip to verify decoding. [Optical checks](../study/joint/VIDEO.md)

## How to read the kit

`Decision.json` records effective fits, search and verification work, any torque shortage, plausible loads, the worst counterexample and the selected margin. `Predicted.csv` shows one model's trajectory and issued setpoints plus the model envelope. `Player.py` accepts an optional CSV with `t_s,angle_deg` and replays the bounded correction to stdout. It never sends a motor command. A slew limit applies to the issued reference, not only the requested one. A `--threads 4` option parallelizes independent trajectories.

The force check allows 7% extra stiffness by default. Set `--rate-tolerance` from the actual spring specification, in percent. The 1.5 mm span allowance is aggregate, including length and mounting error. These allowances bound the modeled peak force over the requested angle envelope. They do not certify dynamics with actual springs, motor temperature, fatigue, backlash, timing, wiring, current, contact loads, machine guarding or structural strength. The templates locate centres on an existing rated fixture. They do not specify threads, fastener strength or structural printable parts. Use the [robot workshop](../WORKSHOP.md) for printable obstacle-course parts.

A qualified lab must verify the parts, interfaces and controller timing and approve any powered trial. Test the actual workpieces independently. Compare repeated original and proposed runs in randomized order under matched loads. Include every abort, reading and failed build. The generated test plan gives the checks specific to that proposal.
