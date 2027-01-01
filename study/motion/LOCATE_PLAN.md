# Can one marked pair survive a lost track?

## Reserve first

The [earlier two-point test](RETURN.md) found only 11 correct pairs
in 38 visible physical checkpoints with the original one-way method.
A second manual anchor helped in some clips and introduced other
errors. A builder should be able to check where a rigid pair went
without spending another click on a guess or erasing the gaps.

Keep the original forward tracker unchanged. Test a separate search
for a **single pair of clicks in frame zero**. Use only the frames
up to each estimate. No future anchor, trial number, obstacle name,
outcome, planned timing or simulator state goes to either reader.
Search after a missed frame is allowed. Interpolation does not qualify
as an image measurement. Both readers must leave uncertainty visible.
A candidate is for human inspection. It cannot certify motion, drive a
motor, purchase a part or count as a task success.

For development use only the four prior development videos, the
previously reported tracking checks, artificial fixtures and the
existing simulated examples. Treat every reused measurement as
development from now on. Freeze the new search before inspecting
the following gallery landmarks or any of the new simulated images.

## Historical physical images

Reserve these six complete configurations for the new tracking test
and use two specified existing recordings per configuration.

| Configuration | Gallery entries |
|---|---|
| Bumps 1 | Astra and Opus |
| Bridge 2 | Sol and Sonnet |
| Seesaw 2 | Astra and Sonnet |
| Rope 2 | Opus and Sol |
| Gap 2 | Astra and Sonnet |
| Gap Drop 3 | Astra and Sol |

The gallery, recorded build outcomes and earlier image-difference
analysis already exist. These are new tracking checks only. They are
not blind physical trials. Use the original gallery revision and file
digests checked by `checks.motion.unmarked.gallery`. Do not distribute
any source frames or media.

Sample from the start at 12 Hz, 480 × 270, for at most 37 frames.
Before running either reader on these images, record by visual
inspection the same ordered pair of near-side hub centres or rigid
chassis details in frame zero and each sixth frame thereafter, including
the final frame when the clip ends between checks. Mark a missing,
obscured, uncertain or off-camera pair as null. Explain each choice.
Keep all cases, including any without a usable anchor. If no first
pair exists neither method gets a start. Use one approximate reviewer
and report this limitation. Publish only the numeric annotations and
their source digests before grading. Do not adjust them after tracking.

## Fresh simulated images

Use V88 and V96 with the original 3.05 s brake from the separate
[approach test](APPROACH_PLAN.md). These layouts are already known.
Reserve complete new settings on four other nominal drawings at 19.1°,
23.4°, 28.7° and 33.4°. Use four stratified triples per angle from
`shuffled(4, "locate-v1/" + str(tenths), BOUNDS)` with the previous
`return_test.BOUNDS` for power, delay and offset. Mirror odd settings.
This yields 32 clips. Supply the exact projected pair initially.
Keep later truth with the evaluator. Use the existing unmarked 12 Hz
480 × 270 projection and border rule for up to four seconds. Report
short sequences and numerical failures. Count every post-anchor frame
before truncation. This does not measure unseen chassis performance.

## Compare

The primary measure in each domain is the number of correct ordered
pairs divided by all visible post-anchor checkpoints. Both points must
be within five image pixels. Also report wrong pairs, unanswered visible
pairs, answers at null checkpoints, median and 95th percentile point
error where answered, and number of clips with every visible checkpoint
correct. As a sensitivity check use three and eight pixels. Show per-clip
gains and losses. Use 4,096 paired bootstrap samples, keeping both
recordings together by physical configuration and both layouts together
by simulated setting within slope. Intervals are descriptive and do not
include manual annotation error. Do not pool the two domains.

Check repeated patterns, moving backgrounds, occlusion and subsequent
return in separate artificial controls. Do not replace the default
tracker on the strength of a trade of coverage for silent errors.
Do not reselect a score threshold after seeing the held-out checks.
