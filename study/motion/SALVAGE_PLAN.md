# Recovering a failed, unqualified starting robot

**Original result.** The strict [compact protocol](COMPACT_PLAN.md) is
ineligible on both chassis. All twelve small-wheel files stalled at about
84% of Ramp 1. All twelve large-wheel files passed. None of the 288
planned starts is eligible and no trial was run in that protocol.
`compact-edits.json` preserves every reference rejection. Recreate this
result with `strict_starts()`. No custom outcomes have been seen for the
three reserved profiles.

## Separate prospective stress test

There are two distinct questions. Can a builder correct an existing
mechanically valid robot that failed the unrelated reference ramp? Can
the same method correct a motor schedule when the robot already passed
that ramp? Keep the submission gate on **all outputs**. A failed source
is accepted only as input to a diagnosis. It can never be selected for
a retry or shipped as a verified target.

* Use all six small-wheel programs as starting files for the untouched
  288 assignments in the original drawing plan. Cycle by setting plus
  repeat as planned. In parallel, use 288 large-wheel starting files
  on independent strata with `compact-certified-v1/` and placement seed
  `compact-certified-placement/` in place of the two earlier stream
  prefixes. Add 16 to the second block's printed setting indices only.
  No candidate trajectory for one assignment is a first attempt for
  another. Keep the two populations separate in reporting.
* Use the same fixed six approved large-wheel files per layout to select
  a retry, excluding the first file. Only the actor of the initial build
  differs between cohorts. No small-wheel retry, even in timing-only.
  Swapping four complete wheels counts as an entire extra chassis.
  The additional offline cost is the 24 primary qualification calls,
  shared equally. Use one clip, no additional probes, at most one trial,
  the same inventory and compiler. No model calls in any arm.
* Compare direct duration change (next higher or lower effective drive
  time after scaling for wheel radius), timing-only, always take the
  nearest supported travel even if that requires wheels, the earlier
  powered-contact rule and a conditional wheel policy. For already
  qualified large-wheel starts, the last four methods use the same
  timing estimator. The conditional rule checks a 1 mm minimum residual
  clearance for a powered plateau near the static contact, then requires
  an estimated stop within 15 mm of the legal interval for a wheel
  exchange. Its speed predictor uses three early windows when locked,
  or 80% average and 20% early speed otherwise. Scale for radius, level
  and 60 ms average delay. Aim 45% into the fit interval. These constants
  are fixed before any camera or retry in this supplemental study.
* Primary contrasts are conditional versus direct and versus
  unconditional travel matching. Report rescues, wasted chassis,
  actual replacements, failed swaps, stops, parts, cost and uncertainty.
  Keep first successes, and use the [original score and repeat
  checks](PLAN.md). Include 4,096 paired whole-setting resamples, with
  stratification by starting population if combining. This is a
  simulation only. Different surfaces and the reduced model can disagree
  with the admission check.

No adjustment to any previous score or controller. The supplemental
procedure is checked into Git before acquiring the initial films and its
anonymous actions must be committed before generating alternatives.
