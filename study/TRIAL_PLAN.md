# Secondary audit of repeated physical attempts

This analysis is separate from the frozen gallery study. It was specified
after observing that study, before looking at the individual trial tables.
The [authors' dataset card](https://huggingface.co/datasets/DeCoDELab/RoboBuilder)
lists 417 real-video rows and 416 videos. Verify video availability rather
than assuming each row is one unique attempt.

Keep the existing four reserved obstacles, all levels and lineages, and
the original 40 eligible simulated passes. Do not refit the predictor or
alter the earlier labels. The aim is to test whether a gallery success hides
one or more earlier failures. Preserve both the positive and negative cases.

* Pin the revision and raw table hashes. Inspect schema first. Record the
  available split tags, trial identifiers and design joins. Exclude calibration,
  all-in-one, early builds and redesigns from the first-submission analysis.
  A repeated recording is not a new robot. Do not map a result to a different
  assembly or program on the basis of robot dimensions alone.
* Require an exact link to the submitted program or an unambiguous published
  trial-to-design key whose design can be checked against our submission.
  Verify recorded trial order and explicit outcomes. Leave missing outcomes
  unknown. If identifiers, order or per-try labels are insufficient, report
  the gap and the coverage that can be verified. Do not infer a trial label
  from the final outcome or the mere presence of a video.
* On matched, individually adjudicated attempts report first-try success,
  any success and all attempts successful per design. Report how many
  gallery successes had a documented initial failure. Separately show
  counts over attempts and over unique designs. Flag disagreement with the
  build-level gallery. For the frozen predictions evaluate first-try Brier
  score separately when identifiable. Report uncertainty resampling entire
  obstacles with common paired indices and retain denominators.
* Keep this as a descriptive sensitivity analysis. Repeated tries may reflect
  operator intervention or stopping after success. They cannot establish
  independent transfer to a new build. Any independently identified redesign
  can describe its own retest only. No new controller is trained on these data.

The import must be reproducible without authenticated dataset access,
network writes, raw footage in Git or downloaded executable dataset code.
The run may read the authors' two small public tables in a project-local
output directory. Keep schema and input hashes as provenance. Reject drift,
ambiguous matches, reused recordings and unknown labels in deterministic
tests. A release regression must pass the recorded replay, package rebuild
and evidence check on all three runs. Do not count software checks as
additional physical runs.
