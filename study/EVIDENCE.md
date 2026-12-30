# Evidence boundary

## Frozen sources

* The [upstream tree](https://github.com/ghadinehme/RoboBuilder/tree/5d8ebfc07a7e99ed870d1777f53cd2ef59fec84a) supplies the simulator, rule variants, inventory, licensed submission files, firmware and CAD. [Blob IDs](upstream.tree) pin the 183 engine files.
* The [authors’ project site](https://github.com/ghadinehme/robobuilder.github.io/tree/ce606cd11281edab7dc90966fa21b02cc3a639a4) supplies the gallery outcomes and clips. `assets/js/data.js` provides the build-level fields. `static/js/site.js` defines the displayed verdict and the selected redesign examples. The [media index](media.json) records 237 file paths and 234 distinct byte digests. No footage or site scripts are republished.
* The [DeCoDELab release](https://huggingface.co/datasets/DeCoDELab/RoboBuilder/tree/55b80cf4a125ba760c37f1a4894f7ce37fb64ce1) provides two small licensed tables, original trial videos and the redesign program. The initial analysis used the gallery. The later [individual-trial audit](trials/README.md) recovered file hashes, identified repeated attempts and checked full submitted programs. The gallery analysis remains frozen.

[The version audit](../docs/reproduce.md#recompute-with-the-original-decision-code)
replayed ten reports with the decision code committed before their
results. They matched exactly on the primary machine. Commit order
alone cannot resolve exposure to historical footage.

## Did the simulator see these observations?

A [visual check of the Opus Steps example](motion/UNMARKED.md#calibration-audit) found different wheel mechanisms in the calibration illustration and the benchmark film. This narrows one possible overlap. It does not resolve upstream exposure.

[Section 3 and Appendix G of the paper](https://arxiv.org/html/2611.23855v1) describe fitting before the benchmark, using measurements and five calibration rounds. Table 25 reports 38 labelled calibration runs and ten validation examples. The initial 15 simulated successes failed across 44 physical tries. The paper explicitly describes the benchmark designs as excluded from fitting. The later table audit found 21 byte-identical video files listed as both early and benchmark footage, including nine on the reserved obstacles. Early rows do not specify whether they were used for calibration. We keep the published interpretation separate from our file-overlap evidence and report [an analysis excluding all affected builds](trials/README.md#prior-exposure). The authors also used failure videos in redesign and sometimes modified simulation in that loop. Their learned default in [learned.json](../robobuilder/sim/params/learned.json) is explicitly fitted.

The gallery record identifies agents, obstacles, levels and filmed runs, but no calibration manifest maps those training and validation clips to gallery hashes. The chronology supports a separate benchmark cohort. We cannot certify that each clip, mechanism or configuration was unseen to the original simulator. Obstacle-level exposure is clear, for example the published steps and ramp cases used to explain model changes. The primary contrast asks what the extension adds conditional on that already trained engine. It is not a blind evaluation of first-principles simulation.

The [initial parameters](../robobuilder/sim/params/initial.json) can be passed to the upstream runner for a counterfactual. The released simulator code also includes structural changes. Changing a parameter file alone does not reconstruct the earlier builds, their 44 trials or the exact historical code.

## Chronology and inclusion

1. [0e1e57c](https://github.com/nazeeh111/RoboBuilder/commit/0e1e57c766da93648c81081285170584bfd8e5a8) fixed all bridge, bumps, steps and seesaw levels and their paired observations before fitting. No use of the all-in-one, calibration or redesign clips as independent benchmark targets. The README and paper contain public examples. Incidental exposure to captions precludes a claim of human or base-model blindness.
2. The [development file](development.json) starts with 46 official passes. Seven have no gallery pair. A wall L2 Astra print-stage record has a gallery print flag but no matching printed spec. Its identity is quarantined rather than inferred. This leaves 38 matches and 30 crossings.
3. [0acfca6](https://github.com/nazeeh111/RoboBuilder/commit/0acfca6a3498b10784fda41f75781cb20e519a4a) fixed [the model](model.json), policy, media features, costs, comparison code and [input hashes](freeze.json) before importing reserved outcomes. The fit reads only development labels. The split checks match the pinned manuscript's ten course IDs.
4. [The reserved set](reserved.json) has 40 accepted designs, 35 matches, 23 crossings and 12 false simulated passes. Five level-three submissions have no matched footage. [f2b9ef0](https://github.com/nazeeh111/RoboBuilder/commit/f2b9ef04c1c4ba5c4f1c3b195ab423e05dc7384a) retains the results. Later library searches use released designs only after scoring. Those searches cannot be claimed as additional held-out tests.

The join requires obstacle, level, agent, print flag, piece count, rounded mass and rounded simulation time. Both clips must exist. Validate exact submitted file bytes, cross-split media digests and a translation-, name- and program-invariant fingerprint of placed parts. A shared identity removes the development example. These checks cannot detect an undocumented alteration to a physical build, or every re-encoding of a video. Never reuse an old clip to label a new program.

## Replayed rope failure

The [original Sonnet robot](../reference_results/designs/sonnet-5.5/rope_L1/cross.json) passed MuJoCo in 5.639 s under its recorded rules, reproduced in [run 52181263210](https://github.com/nazeeh111/RoboBuilder/actions/runs/52181263210). There are three chain loops. A replay is valid under those rules, while the current two-loop cap blocks a fresh submission.

In the stationary real camera the robot remained near the starting edge. At 8 Hz the physical view has 56 samples. Motion above the screen threshold occurred in 25.45% of adjacent intervals, versus 77.27% in the follow-camera simulation. A second encoding of the same failure differs in mean absolute luma by 0.433 on a 0–255 scale. It is a duplicate view, not a second physical attempt. The authors' retest shows a different robot crossing. The gallery itself does not give the exact redesign program. The later [trial archive](trials/index.json) links the original simulation to the [full redesign](../examples/rope-retest.json) by ID. The fresh program digest starts with 51f9dc50310f. All three original trials failed and all three redesign trials passed. We do not infer a particular take number for the edited gallery footage.

Motion uses border-cropped grayscale differences after removing the median exposure change. Quantile span of the changing pixels is a cue, not a metric trajectory. The two cameras do not share a coordinate system. The [four historical ramp brackets](motion-development.json) are estimates on edited clip clocks. Cadence changes and cropping can bias timing. Do not tune real brake commands from those brackets.

## Links to preserved runs

[Four reference checks](https://github.com/nazeeh111/RoboBuilder/actions/runs/52176870776) · [New ramp shortlist](https://github.com/nazeeh111/RoboBuilder/actions/runs/52181255500) · [Development friction probe](https://github.com/nazeeh111/RoboBuilder/actions/runs/52184989959) · [Reserved friction probe](https://github.com/nazeeh111/RoboBuilder/actions/runs/52186761556) · [Wider program set](https://github.com/nazeeh111/RoboBuilder/actions/runs/52189034060) · [Printed part comparison](https://github.com/nazeeh111/RoboBuilder/actions/runs/52235855785). Each recorded result in this directory includes its full design digest or an exact join key. The source releases are credited in [NOTICE.md](../NOTICE.md).
