# What could change a decision at a loaded joint?

This extension starts at `6b61383`. An engineer has commands, a drawing
and one attempted motion. The useful question is which changes still
work if the explanation of the first attempt is wrong. A changed motor
setting has a recorded outcome in some archives. A mechanism we invent
has no such outcome. We will keep those evaluations separate.

## Reserve before fitting

At registration we have read papers, documentation, the field names,
archive structure and setup headers. We have not plotted or scored
any of these new position, current or torque streams. The archive
authors and their published models have seen some or all of them.
They are public data and cannot constitute an external blind review.

Use the three public BAM acquisitions below. Pin the archive digest.
Read original logs only. Never count a processed copy as another trial.
Setup means arm and payload masses, lengths, inertia and the actual
output. In the MD-300 recordings prefer the recorded geometry fields
over the generic length. Preserve a setup where nominally identical
hardware has a repeated recording as one statistical unit.

| Acquisition | Use | Archive SHA-256 |
|---|---|---|
| [Waveshare ST3025](https://github.com/i1Cps/duck_mini_pro_headless/releases/tag/st3025-bam-data-v1) | Development | `ae103fe4f05d825005944a860c5de0a0505cd629698b3b54f1f8ff0404120017` |
| [MangDang MD-300-150](https://github.com/mangdangroboticsclub/bam/releases/tag/md300-data-v1) | Output 1 development. Reserve whole outputs 2 and 3 | `d0ad06eb792c02e94801a91a8fd85c342af4a6f2f82b99c413e2f5c1ebbdf1f6` |
| [Unitree J288](https://github.com/lachlanhurst/bam/releases/tag/unitree-j288-v1.0.0) | Only `l75_m70` available for development. Reserve every other setup, including validation | `4e617b21c61f2f7667e574dc09555164734333c5b8d98089d17eb9bd7cc007d3` |

Keep the output with the third rod and the J288 validation setup for a
last check if development on the first reserve becomes necessary. Do
not modify predictions after inspecting their grades. Name any additional
analyses separately. Do not train on vendor fits. Archive descriptions,
general motor equations and hardware settings are admissible. Treat
pre-identified parameters as a privileged reference wherever their
calibration overlaps. Never impute a different trial's outcome.

## Hidden physical predictions

* Inventory every file. Evaluate position commands shared by the three
  families, `sin_sin`, `sin_time_square` and `up_and_down`. Retain stops,
  censored runs and coverage. Do not treat torque commands as position
  commands. Keep unmatched records in the inventory. Compare against the
  exact measured trace per changed gain. Repetitions do not increase the
  number of independent devices. Short and long levers, masses and gains
  are interventions chosen by the source experimenters.
* Reveal just the lowest proportional gain, then lowest derivative
  gain where tied, on the given setup and motion. Supply command,
  enable flag and measured angle. Predict the other recorded settings
  with this observation. No later motion or pilot results, currents,
  drive telemetry, pre-fitted values, dates, file names or identities
  enter the predictor. Standardize clocks without using later motion for
  alignment. Keep test-only outcomes in a different process. Prohibit
  cross-case state. Also test the harder change of load or lever on a
  different setup using just a light calibration and the new drawing.
* Grade all assigned changes. Primary metric is mean absolute angle
  error with equal weight for each recording, then within each setup.
  Include tracking error, changes in tracking error, direction, interval
  coverage and width, false passes, calibration, ranking regret against
  the best recorded change, total work, missing outcomes and errors by
  device. Report a five-degree mean tracking target and sensitivities
  at two and ten degrees. Cameras or physical trials at a different
  setting cannot verify a newly generated control program.
* Compare to replay of the observation, perfect tracking, simple gain
  scaling, a single physical fit, a distribution over mechanisms and
  a strong simple action rule such as highest gain. Do not silently
  select a favourable competitor. Report model work, observed trials
  and paired uncertainty at the whole setup level. Only three reserved
  output types are available, two in the same module family.
* If testing an extra measurement, register its action set and score
  before reading outcomes. Charge every request and compare with
  doing nothing and a fixed measurement with the same opportunity.
  A better fit alone cannot establish a better decision.

Separately reserve all responses in the [Neural Actuation Dataset](https://github.com/Frank-ZY-Dou/Dynamics-Modeling/tree/c9848778e6e10b139086d666a5734007f98018c8/NeuralActuator)
and the [SO-101 actuator study](https://github.com/KarinaKKarinaK/ActuatorID.jl/tree/a2d73e30373286b265b310f32fc4f4647049fcd5).
We have seen some authors' aggregates. Teleoperation can make the
commands themselves depend on the load. Exclude weight labels, derived
forces, future positions and hardware telemetry from command-only tests.
Use separate plans if their mechanics support additional evaluation.
The existing RoboBuilder observations have already been examined.

## Generated designs

Develop the designer on its own approximate mechanics and explicit
development cases. Commit the new simulation protocol, sources, families,
costs, outcomes, budgets and methods before evaluating hidden cases.
Separate the reference engine and observation generator from the
designer. Freeze generated plans before scoring them. Test a change of
engine, actuator faults, sensing and load assumptions. Account for
abstentions and failed parts. Include a control-only competitor under
the same budget. An off-axis load, contact or flexible link may invalidate
a rigid single-joint prediction. Show concrete failures. No physical
operation is authorized. No generated spring, bracket, joint or program
has physical success credit.
