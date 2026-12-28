# Follow the original robot into its replacement

The first audit already read the published labels and reported aggregate
redesign outcomes. This is an exploratory analysis of the original
holdout. We have checked the presence of follow-up recordings and their
take indices. This document fixes the next analysis before computing
its paired predictions. No part of the frozen fit or decision rule changes.

Use all nine authors' hardware-loop simulation passes on bridge, bumps,
seesaw and steps. Require their original simulated submission, immutable
author and task links, changed hardware and command hashes, and new
geometry. Verify the redesign JSON against the released hash and extract
only design-side counts. Use each release's reported time, mass, number
of pieces and print count. A recorded verdict applies
only to that exact robot and program.

1. Start with each exact original's try zero and its recorded camera cue.
   Forecast only after an observed failure. The original clip cannot
   describe the response of the replacement. Form a prediction for each
   corresponding author redesign without reading any of its attempts.
   Use the original frozen probability model, and compare leaving it
   alone, always applying the shared-error adjustment, and applying it
   only when the decision is to correct. Compare the upstream nominal pass
   and development constant as well. These are forecasts conditional on
   the published redesigned submission having passed simulation.
2. Score against the replacement's own try **zero**. Separately evaluate
   any documented success. If there is no positive and any published
   verdict is missing, the latter is unknown. Do not reindex recordings.
   Report the squared probability error and paired changes. Enumerate
   the missing binary outcomes to bound each contrast using the same
   possible truth under both methods. Repeat after removing early
   overlapping clips and non-byte-identical originals.
3. For these same cases, compare the original's try **one** with the
   replacement's try **zero**. These are two paid tests each including
   the first failure. One branch reuses a design and the other changes
   it. Count distinct unsuccessful design geometries, assuming one
   assembly per geometry and no rebuild between takes. Use one unit per
   attempt plus pieces / 200 and 0.5 per printed design on first use.
   Keep missing replacements visible. Report paired whole-obstacle
   intervals over observed outcomes and bounds across all eligible
   cases. Show false passes, successful tasks, tests and cost per success.
4. Decode and verify the exact public clips for all the second takes and
   all available replacement attempts. Check any early hash matches.
   Use no replacement video or post-run variable for prediction. The
   source index was available earlier, so enforce this separation in
   the prediction interface. Include failure cases and unknowns.

The redesign subset is selected by the authors after failures. They may
have seen all the original takes. No assertion is possible about the
effect of assigning the redesign after just one failure, the relative
ability of different coding models, physical cost savings or the benefit
of asking for another measurement. A retry is a new crossing attempt.
It is not a diagnostic sensor reading. The design-change counts are
proxies and cannot establish the number of physical chassis discarded.
