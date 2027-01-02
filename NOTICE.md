# Sources and reuse

This extension includes RoboBuilder by Ghadi Nehme, Dahyun Nam, Akshay
Govind Srinivasan and Faez Ahmed (2026), [paper](https://arxiv.org/abs/2611.23855),
[source at 5d8ebfc](https://github.com/ghadinehme/RoboBuilder/tree/5d8ebfc07a7e99ed870d1777f53cd2ef59fec84a).

* The original Python package, agent documents, docs, scripts, tests and
  firmware retain the upstream [MIT notice](LICENSE). The files with an
  explicit BSD-3-Clause header retain [that notice](LICENSE-BSD) as well.
  New extension code is under MIT. The Python package in robobuilder/ is
  byte-for-byte upstream. study/upstream.tree records its Git blob IDs.
* The upstream data in reference_results/ and real_world/ (excluding
  firmware) retain [LICENSE-DATA](LICENSE-DATA),
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  examples/{comet,twin,pair,chain}.json are renamed copies of the Sonnet,
  Astra, Opus and Sol ramp L1 Cross submissions respectively. Derived robot
  designs, build specifications and results in this project are adaptations
  with changed geometry, programs, selection, measurements or formatting
  as recorded in their provenance. These adaptations use CC BY 4.0.
* [DeCoDELab / RoboBuilder](https://huggingface.co/datasets/DeCoDELab/RoboBuilder/tree/55b80cf4a125ba760c37f1a4894f7ce37fb64ce1)
  by Ghadi Nehme, Dahyun Nam, Akshay Govind Srinivasan and Faez Ahmed
  provides the trial records and the Sonnet rope L1 hardware-loop redesign.
  The design in examples/rope-retest.json and the RopeRetest package is
  unchanged from loop/sonnet-5.5/rope_L1/redesign_design.json. Derived
  trial indices, motion measurements, assembly sequences and diagrams are
  adaptations. The data and these adaptations are under CC BY 4.0.
  See LICENSE-DATA and https://creativecommons.org/licenses/by/4.0/.
* [Project gallery](https://github.com/ghadinehme/robobuilder.github.io/tree/ce606cd11281edab7dc90966fa21b02cc3a639a4)
  by the same authors provides the observed outcome facts and paired video
  sources. The gallery code, footage and frames are not included. Fetch these
  independently for local re-analysis. Credit the authors when reusing results.

This project has no affiliation with or endorsement from the upstream authors.

The offline assembly viewer embeds unmodified IBM Plex Sans (variable) and
IBM Plex Mono (regular) from Google Fonts. Copyright © 2017 IBM Corp. with
Reserved Font Name Plex. Both are distributed with their [SIL Open Font
License](forge/viewer/fonts/OFL.txt). Source blobs in google/fonts are
30f837e8b02e8ecddce6cbebc425b1f422392515 and
0c9770d5183ba60dc4350d3e011b782a320761ae respectively.
The geometry shown by the viewer is derived from the bundled RoboBuilder
visual meshes. The teal instructional colours are added by this extension.

## Joint redesign and measurements

The vertical lever examples, simulation footage, generated geometry,
controls, evaluation harness, figures and workbench are part of this
extension. The portable lab embeds the same IBM Plex fonts under their
included OFL. The Box2D 2.4.1 and MuJoCo 3.12.0 solvers are external
dependencies. No solver binaries are in the lab.

The [acquisition ledger](study/joint/PLAN.md) credits the three BAM
experiment releases. The [recorded comparison](study/joint/RECORDED.md)
reports our numerical predictions, errors and decisions on those logs,
including a separate reference using [Rhoban BAM](https://github.com/Rhoban/bam).
The [optical check](study/joint/VIDEO.md) credits the Atzingen recordings.
The raw third-party recordings, encoder logs and pre-fitted actuator
models are not redistributed with this extension. The recorded redesigns
and measurements remain the work of their experimenters.
