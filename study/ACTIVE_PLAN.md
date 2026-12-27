# Follow-up virtual experiment

The first virtual study in WORLDS.json is preserved in full. In 56 of
60 simulated episodes every admissible design had the same outcome.
The selected first proposal failed 34 times and always led to a change in
predictive weights. The synthetic assay never justified its assumed cost.
An action-specific field claim would be unfounded.

Test a wider design and control grammar, accounting separately for building a
chassis, reprogramming one and taking a measurement. This follow-up changes
both the virtual task distribution and the comparison. Do not merge results
or choose the better one for reporting. Freeze this plan before simulation.

* Use the six original validated proposals plus every passing design in
  diversity.json. Rerun the immutable official judge to determine eligibility
  only. All policies share this grammar, the same shuffled program stream
  and fabrication limits, one stock inventory, a ceiling of two physical
  attempts and one diagnostic, and a cost ceiling of 2.30 units. Charge 0.20
  per attempt plus 0.80 for a new morphology and 0.10 for a measurement.
  Count a wasted chassis only when none of its attempts crossed. Also count
  all failed attempts to avoid hiding repeated failures on one chassis.
* Use a common 64-member prior (seed 172391) with independent uniform
  traction 0.58–1.03, motor scale 0.76–1.14, rolling loss 0.018–0.062,
  latency 0–115 ms and start error within 5 mm. Reuse its predictions across
  all arms and charge the same precomputation ceiling. Upstream approval
  alone accepts the first passing proposal in the seeded order and a fresh
  proposal on retry. Direct feedback edits the design after reading the
  virtual camera. The active controller uses that same measurement, a
  posterior over discrepancy mechanisms, and a decision about buying a
  motor test. A different gear set counts as a different morphology.
* Hold out complete combinations from a four by four crossed grid of grip
  (0.62, 0.74, 0.86, 0.98) and motor scale (0.80, 0.90, 1.00, 1.10).
  Within each use the five split seeds. Jitter both by up to 0.018, and
  use independently drawn drag (0.02–0.065), start shift (±7 mm), delay
  (0–120 ms), an extra 0–2.5 mm lip and a landing shortened 0–35 mm. Draw
  in that order with Python Random seeded by the string
  'active-grid-1/{row}/{column}/{seed}' and zero-based indices.
  The lip and landing perturbations are absent from the prior. Cluster at
  the grid-cell level. No search over grid outcomes.
* Give the objective five units per task solved minus actual experimental
  cost. A stop decision records a failure. The assay reports a speed bin,
  wrong 10% of the time by design. Evaluate success, costs and waste versus
  the two baselines and an ablation with no access to extra measurements.
  Log how often the extra information changed an action. Use a second
  ablation disabling the simulator update. This experiment addresses
  decisions under this particular simulator shift only.
