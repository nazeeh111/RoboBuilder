# What a stalled joint cannot tell you

**A repair can expose a load the failed robot never felt.** Consider a lever
that stalls at 38° and must reach 81°. A workpiece starts resisting somewhere
from 49° to 59°. In the simplest model its resisting torque is stiffness
times travel beyond engagement, and zero before engagement. Every stiffness
gives exactly the same torque throughout the failed motion. With the same
drive, initial state and sensor noise law, every one gives the same
distribution of shaft readings. Even perfect shaft tracking cannot tell
them apart. Seeing the workpiece, measuring it separately or reaching it
with a different motion changes the available information.

That makes the **choice of a repair** a useful target. Generate mechanisms
and commands, ask which survive several explanations, then price the
readings that would change the choice. This is a specific application of
decision-focused experiment design to a retrofit with finite stock.
The drawing supplies the potential engagement range and load bound.
The software cannot infer either from an unexcited shaft.

In the [development example](../../examples/joint), the same recording
supports two decisions. With a bound of 0.20 N·m, one raised spring spans
the four tested loads. With a bound of 0.32 N·m the planner requests a
workpiece reading at 65°. The original search selected one spring at the three lower readings
and two at the highest. The [later review](REVIEW.md) overturned the
third choice after a gauge counterexample. Compare the [filed plans](cell.json) against
[Box2D](cell-box.json) and [MuJoCo](cell-mj.json). The initial angles are
identical across the four loads **within each engine**. These are disclosed
simulations. The engines share the task, controller specification and many
physical assumptions. Agreement leaves common errors undetected.

## What existing methods already do well

| Engineering problem | Prior result or implementation | Consequence for this project |
|---|---|---|
| Invent a morphology and control it | [RoboGrammar](https://github.com/allanzhao/RoboGrammar) searches graph-generated robots. [AGCCD](https://arxiv.org/abs/2612.23116) combines parametric mechanisms, controller synthesis, failure tracing and mechanical verification. | Generating a mechanism or explaining a simulated failure alone is a weak claim. Check whether a specific change survives a different explanation. |
| Optimize through physics | [DiffHand](https://github.com/eanswer/DiffHand) differentiates through contact-aware design. [COSMIC](https://arxiv.org/abs/2605.12654) couples topology, material and policy. [Zhong et al.](https://proceedings.mlr.press/v211/zhong23a.html) show errors in some contact gradients when normals change. | Here the choices include discrete springs, mounting planes and hole coordinates. Use inverse dynamics to screen layouts and forward runs to test the resulting programs. This search offers no global optimum or material-strength result. |
| Share load with a spring | [ANYmal](https://arxiv.org/abs/2301.03509) demonstrates real knee spring and policy optimization. [Multi-task parallel elasticity](https://arxiv.org/abs/2409.08889) gives convex conditions for effort savings. [Wire-wrapped cams](https://arxiv.org/abs/2306.12971) expose the importance of friction and tolerances. | Specify tracking, sustained hold, travel and force together. An efficient spring may still miss the hold. The [torque tests](../../forge/joint/limits.py) can exclude software under explicit assumptions. A missed search alone cannot establish impossibility. |
| Identify a simulator | [MuJoCo system identification](https://github.com/google-deepmind/mujoco/blob/main/python/mujoco/sysid/README.md) fits parameters against sensor residuals. [BAM](https://github.com/Rhoban/bam) models servo friction. [BayesSim](https://arxiv.org/abs/1906.01728) infers simulator parameter distributions. | Keep several [effective response laws](../../forge/joint/evidence.py) that fit and disagree in required torque. They form a finite challenge set. No calibrated posterior over fault causes follows from their frequencies. |
| Decide what to measure | [SPI-Active](https://proceedings.mlr.press/v305/sobanbabu25a.html) optimizes information in excitation trajectories. [Task-oriented exploration](https://arxiv.org/abs/2006.01952), [AdaptSim](https://proceedings.mlr.press/v229/ren23b.html) and [goal-driven experiment design](https://arxiv.org/abs/2605.26093) directly connect adaptation or measurement to downstream performance. | [Price each gauge location](../../forge/joint/choice.py) by which already-scored actions remain plausible after a noisy reply. Large disagreement can have zero value when the same change wins. The price model and response grid are assumptions worth varying. |
| Reason from images and predict failures | [Vid2Sid](https://arxiv.org/abs/2602.19359) adjusts simulator parameters using paired videos. [IRIS](https://arxiv.org/abs/2603.16432) tests inverse inference with measured physical parameters. [WorldTruth](https://arxiv.org/abs/2612.11851) examines whether robotic world models preserve failure events. | Grade the actual threshold violation and missing tracks. Our [phone-video check](VIDEO.md) measures projected angles against a second image detector. Shared calibration error remains invisible. |

## Which physical records can answer which question?

* **Did a changed gain work on this exact rig?** The [three servo
  archives](PLAN.md) contain executed settings and measured responses.
  The [filed comparison](PHYSICAL.md) uses one low-gain observation.
  On 111 and 68 reserved changes respectively, mean absolute angle error
  with equal weight per setup was 0.961° and 0.818° for residual transport,
  versus 1.441° and 0.784° for the simpler friction fit. The highest
  recorded proportional gain matched both methods on all 17 and 11
  recoverable five-degree misses. [Scores and decisions](Predictions.zip)
  include [BAM's pre-fitted reference](../../checks/joint/reference.py)
  separately because it may have seen these data. These recordings test
  gain forecasts. They contain no execution of the spring proposals.
* **Did an obstacle prediction survive a first attempt?** The [upstream
  paper](https://arxiv.org/html/2611.23855v1) reports 16,427 simulations
  and 12,774 robots. The [dataset card](https://huggingface.co/datasets/DeCoDELab/RoboBuilder)
  lists 16,850 and 13,534. Keep the denominators separate. The [release
  audit](../trials/README.md) covers 417 physical rows, 416 paths and
  395 distinct video digests. Of 40 reserved simulated passes, 29 have
  matched recordings. All 11 missing designs are level three. The paper
  says benchmark designs were excluded from fitting. Twenty-one video
  hashes occur in both early and benchmark groups. This leaves calibration
  exposure unresolved. In [the authors' redesigns](../redesign/README.md)
  hardware and programs changed together after selected failures. Selection
  and coupled edits prevent attributing a change to either one. The lesson
  from [causal confusion in imitation learning](https://arxiv.org/abs/1905.11979)
  applies here too. An intervention that separates competing explanations
  is more informative than replaying the same policy.
* **What transfers between machines?** [DyRET](https://www.nature.com/articles/s42256-021-00320-3)
  changes leg geometry across terrains. Its [earlier experiment](https://arxiv.org/abs/1803.05629)
  also varies supply voltage. The [raw data](https://doi.org/10.6084/m9.figshare.12661619)
  were unavailable here. [Verti-Wheelers](https://people.cs.gmu.edu/xiao/Research/Verti-Wheelers/)
  pairs images, wheel and ground speeds with operator inputs. The [recordings](https://doi.org/10.13021/ORC2020/QSN50Q)
  span different rock layouts and manual driving. A hardware comparison
  would need matched approaches, terrain and commands. Neither study gets
  a repair score here.
* **What about multi-joint manipulation?** [NeuralActuator](https://arxiv.org/abs/2607.11734)
  includes payloads and degraded motors. Its [schema](https://github.com/Frank-ZY-Dou/Dynamics-Modeling/blob/c9848778e6e10b139086d666a5734007f98018c8/NeuralActuator/docs/dataset.md)
  reveals two leakage paths. Some force columns encode weight and one
  Franka reference uses future positions. Split by intervention before
  loading responses and audit command matching. [SO-101 actuator logs](https://github.com/KarinaKKarinaK/ActuatorID.jl/blob/a2d73e30373286b265b310f32fc4f4647049fcd5/docs/HARDWARE.md)
  likewise require separating published calibrations from new tests.

The decisive physical test would randomize hidden workpiece loads after
matching a free stroke. Freeze the policies, charge each reading and part,
and execute both proposed and baseline changes on replicated fixtures.
Report failed holds and abstentions together. Until then, fewer wasted
physical builds and transfer to a whole robot remain open questions.
