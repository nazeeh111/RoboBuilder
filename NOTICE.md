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
* [Project gallery](https://github.com/ghadinehme/robobuilder.github.io/tree/ce606cd11281edab7dc90966fa21b02cc3a639a4)
  by the same authors provides the observed outcome facts and paired video
  sources. The gallery code, footage and frames are not included. Fetch these
  independently for local re-analysis. Credit the authors when reusing results.

This project has no affiliation with or endorsement from the upstream authors.
