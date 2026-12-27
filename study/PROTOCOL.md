# Evaluation plan, before fitting

Freeze by obstacle. The four reserved geometries in split.json include their
complete lineages. Do not use any of those designs, outcomes, videos or tuning
feedback for fitting, model choice or example libraries. Quarantine development
duplicates of evaluation robots or clips, mixed all-in-one runs and ambiguous
joins. Published aggregate results and the upstream README (including example
captions) are already public. This is a prospective split for this extension,
with no claim of author or foundation model blindness.

The released learned simulator has prior exposure to real data. Audit the
authors' calibration history, benchmark and redesign cohorts. Keep upstream
unchanged. Report uncertain exposure, avoid recycling calibration cases as
independent tests, and distinguish corrections fitted here from upstream.
Freeze model and policy before reading reserved outcomes. Keep failures,
abstentions and missing evidence visible. Do not tune to the reserved results.

* Replay historical predictions on the exact evidenced builds. Evaluate
  corrections paired against unchanged predictions on unseen obstacles.
  Count a false pass when simulation predicts success and the matching
  physical outcome fails. Report denominator among predicted passes,
  coverage and errors among all eligible cases. Preserve per-build and
  per-obstacle counts. Repeated videos are not independent robot builds.
* Compare unchanged upstream, direct video feedback and the learned policy.
  Within each comparison use the same proposer, random seeds, inventory,
  fabrication constraints and total resource ceiling. Count measurement
  and correction costs. Separate matched historical replay from new-design
  simulation and any future prospective physical comparison. Missing
  counterfactual outcomes stay unknown. Do not grade new designs with old
  videos. A synthetic teacher or a reduced model is a stress test only.
* Report task success, failed builds, tests per success (total tests divided
  by total successes, undefined at zero), costs, paired differences and
  uncertainty clustered by obstacle. Distinguish requested and actually
  consumed resources. A policy that never builds cannot demonstrate success.
* Use a development course for the recommended build. Require the official
  inventory and fabrication checks, plain and nudged runs and an executable
  dry run. No physical deployment is authorized here.
