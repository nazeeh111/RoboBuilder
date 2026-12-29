# Transfer through an unfamiliar camera and a supplied side section

## Registration

The first fixed-menu, contact, M-wheel and compact studies have been
scored. No gate or custom trial has been run for the two chassis below.
This test uses the **unchanged** `forge/repair/salvage.py` rule deposited in
953bd4b and the original red marker extractor. It cannot fit a model to
past or new custom-course outcomes. No new retiming or redesign search is
allowed. This is an additional prospective test of generalization across
simulated images and layouts. It cannot show a real transfer.

Reserve K88 with the front module of the 96 mm pair one stud inwards
(axles +40 and −48 mm), and K96 with both modules at ±48. Fit the two
3.2 mm additional plates of the compact layout. Use the same stock wheels,
shaft centres, Y origins, programs, battery, wiring, receiver and constraints
as in the [compact plan](COMPACT_PLAN.md). Preserve all 24 checks. Every
output must have independently passed the unmodified stock three-run
Ramp 1 qualification. Supply a mechanically valid failed robot to the
diagnostic tool even if it never passed that qualification. The fixed
policy offers only a matching large wheel set. Require at least two
qualified large programs per layout or drop and disclose that layout.
No selection on other first observations.

## Evaluation before inspecting film

Use three new user-drawn profiles, starting at X = 0 and ground level.
Coordinates and dimensions are in millimetres. All landings are level.

- `pass` rises to H at 155, falls to 0.45H at 245, rises again to H
  at 385 and stays level to 470. H from 40 to 82.
- `joint` goes from 0 to −16 at 130 and back to 0 at 210, stays level
  to 475 and has two transverse thresholds of radii H and 0.6H centred
  at 295 and 398 on the zero datum. H from 8 to 18.
- `cut` stays level to 70, descends to −H at 190, rises to 12 at 350
  and falls to 0 at 450. H from 26 to 76.

Use the compact test's distribution, 12 strata per column, and a fresh
stream `camera-v1/` + wheel size + `/` + profile. Placement uses
`camera-place/` + size + `/` + profile/index/seed. Repeat 117, 283, 419.
Use the same setting and camera parameters on each layout. Program index
is (setting plus repeat index) modulo six. Index large-wheel settings
separately by adding 12. Each population has 216 starts in 36 settings.
Report them separately. Require the part-contact 3D judge and the
five-second hold endpoint. Recheck every seed 117 start and every
candidate for it at 0.5 ms.

## Observation contract

Encode fresh subpixel side videos at 640 × 360, 24 Hz, using the simulated
8 Hz positions with interpolation. Vary the framing, H.264 quantization,
background, marker size, forward direction, horizontal scale, pre-roll,
brightness and deterministic sensor noise. Include a known physical ruler,
and keep the flat camera perpendicular. The video has no trial metadata
or latent parameter labels. Deliberately obscure one marker in every
twelfth scheduled clip. Check that this prevents issuing a repair.
Use the builder-supplied camera calibration and measured horizontal motion
only. Keep both the true geometry and a second operator reading rounded
to the next 2 pixels per metre with an independent ±1 pixel origin error.
Recompute both sets of decisions anonymously. Never use the poses as a
substitute for a failed decode. Store the first observations, codec hashes
and decisions before running any alternate program.

## Endpoints

Compare clearance and timing to direct video correction, unconditional
wheel and travel matching, timing only and the earlier powered-contact
rule at one retry. Same options per chassis, film, inventory and costs
in each arm. The primary contrasts are the frozen conditional rule versus
direct feedback with both calibrated and perturbed readings. Also measure
the change in the actual decision if the ruler is wrong. Keep invalid
clips, first passes, omitted changes and known failures in the denominator.
Report unsuccessful chassis, additional assemblies, rescue rate and costs
with 4,096 paired resamples of full settings. The commercial cost and
real success of any change remain unknown. Do not tune on this sample.
