# A new test of whether the second assembly can be justified

The first coding-model trial had 35 of 50 virtual situations without a
successful option. Spending another assembly had no possible benefit in
those 35. That finding motivates a follow-up, not a change to the first
results. Lock the code and this plan before generating any new responses.

Use the same 16-code language, GGUF, five seeds, stock, firmware timings,
official judge, budget and cost units as CODER_PLAN.md. Use twelve entirely
new cells, with the first 12 points of a scrambled, stratified grid seeded
by 510041. Stratify the coefficient of grip over 0.60–1.04, motor scale
over 0.76–1.14, control delay over 0–120 ms, lip displacement over −1–4 mm
and landing shortening over 0–45 mm. Jitter grip and power by ±0.015 and
vary drag and start position per repetition. Do not preselect for difficulty
or availability of a successful design.

The operational question after a failure is whether a different setting or
chassis can still succeed. Approximate shared errors by 64 frozen simulator
settings. Condition on the actual first failure, then use the camera cue and
approach time to reweight those settings. Predict the probability of recovery
by every other program. Do not dilute the inference with settings that
already predicted a pass for that first program.

Compare the expected net utility of continuing, stopping, or buying a reading
of speed or traction before making that choice. A reading costs 0.1 units
and returns the correct of three bins with assumed probability 0.90.
The speed bins are split at 0.91 and 1.035 times nominal, the grip bins
at 0.71 and 0.87. Previously unmeasured lip displacement, timing and distance
remain nuisance parameters. These are assumptions for this experiment only.
Only ask for the reading with the largest positive net information value.
The controller keeps candidates within 0.25 utility units of the best
positive option. Qwen completes the program within that narrowed language.
A singleton means the controller determined the entire remaining choice.

Compare paired runs of upstream-order control, direct feedback, the earlier
active policy, this guarded compiler and the same compiler with measurement
disabled. Keep the first proposals identical. Do not alter the controls on
new outcomes. Primary measures are unsuccessful chassis per assigned task
and task success. Also count missed rescues, measurement use, same-chassis
retries, utility, inference usage and cost. Bootstrap by the twelve cells.
Report hard cases and all arms, even if the control wins. This is a new
simulation experiment, not a prospective physical trial.
