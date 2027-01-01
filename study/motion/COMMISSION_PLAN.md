# Choose a drive and program from measured ramp options

A builder who has not picked a layout should be able to start with a
drawing and the stock on hand. The preloaded studies have already been
scored. This engineering example uses the same two known drives and
unmodified camera. It is separate from every earlier comparison. The
new selection rule must not open any earlier restart results.

Before simulating the new options, publish this plan, task, selector and
input generator. Compare P88 and P96 with no change to either assembly.
Both are 31-piece raised L drives with checked installation paths. Use
the stock crossing and stop checks of the preloaded study. Restrict
choices to a 3.05 s timer, 2.75 s timer or 3.05 s installed with the
advance-only camera. The latter can advance to any of the four checked
earlier slots. All motors start at level 6 with a 25 mm gap.

## Screen for a builder

Take three nominal drawings on the stock hinged ramp generator at
22.4°, 27.8° and 30.6°. Use the resulting discrete height and distance,
a 352 mm level section and rubber mat. The user can give a finite set
of possible angles with measured crest distance, rise and uncertainties.
Never claim to handle all slopes between the declared ones. Screen all
remaining admissible layouts and programs. Do not project results from
one angle or frame onto another.

Use three design checks per candidate. Start at nominal power, centre
and time. Add one 0.96 power case with 20 ms extra delay and a 1 mm
offset, and one 1.09 power case with 60 ms extra delay and a −1 mm
offset. Use the same optics as the earlier study, with different
fixed calibration errors across the three checks. Match every case
across all six choices. This costs 54 simulated tests for the full
bank. The offline default replays their measured outcomes and checks
the original files. Arbitrary new drawings require fresh simulation.

A choice has to meet **all** three primary stops and the additional
last-second tyre-margin and height diagnostic in every remaining
drawing. Do not select a best failure. If several work, first reuse
an explicitly supplied exact starting assembly, then prefer the
simpler fixed program over a camera and then the unedited 3.05 s
timer over a static edit. Next maximize the worst final-second edge
margin. Resolve a remaining tie by name.

If no common choice works and a drawing measurement can isolate at
least one feasible subset, ask for a discriminating rise or crest
distance. Rank measurements by how many different action sets they
separate at their stated uncertainty. Otherwise stop with the failing
checks. Use any near miss for diagnosis alone. A layout that runs out
of parts is ineligible, regardless of score. Do not add a powered
interface. The dry decision is for a possible build under uncertainty.

## Separate new perturbations

Commit all singleton and combined choices before evaluating new
conditions. Draw six matched settings per drawing, with both layouts
together. Use the original shuffled sampler with seed `commission-v1/`
and the nominal angle in tenths. Use one draw for each of the eight
columns in the earlier bare camera stress bounds. Reflect odd indices.
Run every alternative for audit. The choice receives one trial per
setting. Report the number of drawings served, the selected choice's
crossings, holds and strict margins, and any false pass relative to
the three design checks. Include no-choice drawings in assignment
totals. Compare against the unchanged 3.05 s program on the same
selected chassis and the two other program types. Treat the paired
conditions as the units. These are prospective simulation checks
within three known drawing options, not independent hardware trials
or another two-attempt rescue comparison. No later result may qualify
a proposal or retune the selector.
