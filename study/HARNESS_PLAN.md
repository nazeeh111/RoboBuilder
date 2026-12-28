# Does the C++ overrun reappear in the released physics?

The Ridge 96 package and the C++ overrun example are already public
within this repository. This is a diagnostic on those two fixed programs,
not a new test of the controller's average effect.

1. Materialize Ridge 96. Use the pinned upstream Cross task, Unix socket
   broker and `brick-bench` tools to validate it, simulate it with both
   camera views and submit the identical bytes for the two nudged checks.
   A fresh task receives just one simulation slot. Check that both contact
   sheets and the submitted snapshot exist.
2. Run the existing C++ overrun case end to end, including the calibrated
   8 Hz camera and policy. Require the original program hash to match the
   first submission. Give its proposed program a separate one-slot Cross
   task with the same checks. Both acceptances must be observed again.
3. Only after both choices are committed, run both programs with
   `RB_SUPPLY_SCALE=1.11` and `RB_SETTLE_DELTA=0.10` in the released
   simulator. Do not change the learned parameter file. This is an
   operating stress, separate from official acceptance. Keep both results
   even if either or both contradict the C++ example.

The supply and command perturbations are the nearest existing controls.
The two engines do not share an identical electrical or contact model.
Differences cannot establish which outcome is physically correct. The
video response driving the revision comes from the original independent
test rig. No real motor, agent login, hardware or paid model is involved.
Only synthetic videos are eligible for the export.
