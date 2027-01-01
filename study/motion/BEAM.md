# A wheel can tell the camera when to brake

The question was whether a visible tyre could replace the red hub
marker. A second measurement during the restart rescued **29 of 46**
failed simulations. Reusing the time seen in the first film rescued
**13**. The marker and the tyre rescued exactly the same cases.
Neither required a new assembly. This study allowed all 16 timers.
It did not require each one to work on the original stock ramp.

[Plan](BEAM_PLAN.md) · [Initial choices](beam-first.json) · [Retry records](beam-retry.json) · [Per method](beam.csv) · [Paired comparisons](beam-results.json) · [Use the camera](../../docs/wheel-camera.md)

## What the reader knows

A person or a drawing marks both ends of the 352 mm level section in
the plane of the near wheels. A fixed side view can face either way.
Use the measured axle spacing, the known wheel radius and a point
16 mm beyond the crest to place a line at the **front of the leading
tyre**. In the ideal level pose, the trailing axle has just cleared the
crest by 16 mm. Pitch, skidding or a wrong projection can break that
correspondence.

At 8 frames per second, sample fifteen brightness values at each of
three locations. Look for at least five darkened samples on approach
and then at least five at the line within four frames. The third strip
checks for a common change of light. Reject a dark starting background,
a disturbed reference or an unconfirmed event. The separate
[process](../../checks/motion/beam_worker.py) receives only calibration
and RGB until a decision. Its [reader](../../forge/repair/beam.py)
cannot see a model name, progress, score or the next image.

Use the first allowed time at least 125 ms after a trigger. If no
reading is available by frame 31 or no time remains, credit no
camera action. A 4.05 s internal simulation deadline is never a
recommended brake. For the newer drive where an original brake
remains installed even on a missed reading, see [Preload](PRELOAD.md).

## Matched simulation

B88 and D112 are new related layouts on six ramp drawings, with six
conditions per drawing. The 72 first trials produced 26 holds. Count a
rescue only when the first trial failed and the single retry held.
A hold needs five seconds of wheel-centre support with 501 samples,
timely brakes and a settled final second. A crossing can fail this
test. It does not assess the full physical contact patch.

| Method | Rescued / 46 | Held / 72 | Crossed without holding¹ | Tests per hold | Cost per hold |
|---|---:|---:|---:|---:|---:|
| Repeat at 3.05 s | 18 | 44 | 31 | 2.68 | 1.85 |
| Direct adjacent time | 16 | 42 | 32 | 2.81 | 1.93 |
| First-film time | 13 | 39 | 23 | 2.46 | 1.97 |
| Red dot on restart | 29 | 55 | 24 | 2.15 | 1.56 |
| Unmarked tyre on restart | 29 | 55 | 24 | 2.15 | 1.56 |

¹ Count these across initial and retry attempts. The first-film time
was unavailable for 22 retries. That arm made 96 attempts and the
others made 118. Costs are illustrative units, with 1 for the first
assembly and test, 0.2 for a retry and 0.1 for a live camera. The
active arms each paid 85.8 units, the direct and repeat arms 81.2
and the first-film arm 76.8. Reused programs are charged in each
method. There were 280 simulator executions across arms including
starts. A divergent repeat stays a failure.

The unmarked camera gained 16 rescues and lost none against the
first-film arm. The difference was **34.8 percentage points** with a
paired 95% range of **20.5 to 48.0**. Against direct correction it
gained 13 and lost none, **28.3 points** with a range of **15.2 to
42.6**. There were 36 independent setting draws, 27 with failures.
The 4,096 resamples keep both layouts together within each drawing.
The intervals condition on this simulator and these drawings.

The camera helped most on B88, rescuing 18 of 20. D112 held on 11 of
26 restarts. In 29 live tyre detections, the line was within one frame
of the evaluator's geometric reference. Seventeen retries produced no
timely event. Two first-run triggers had no matching geometric event.
The two camera arms issued the same nonempty command 27 times. Their
identical verdicts are not proof of equivalence.

**Two checks change the interpretation.** The first acquisition
used the wrong motor names for the twin drive. [The recorded mapping](BEAM_CLOCKS.md)
corrected ten initial credits before the retries, retaining both
versions. A [separate subsequent stock screen](passage-gate.json) then
tested the exact files for all 16 clocks on three layouts. Of the 29
successful live tyre retries only nine also passed the stock crossing
and all three stock holds. None of the large-wheel D112 and SF104
files passed the stock crossing screen. Do not count the unfiltered
29 as approved patches. The builder withholds an unqualified time.

## What the real videos establish

A separate [assisted image check](beam-gallery.json) used three
published Ramp 1 views. With the [saved marks](beam-annotations.json),
the first detected changes were frames 17, 21 and 18 for Opus, Sol and
Sonnet. All three match the single human reading on the same 8 Hz
grid. The annotator had seen the outcomes. The far end of the landing
was estimated. The Sonnet span was outside the two-point rule and its
sampling strips were placed manually. Frame zero is the beginning of
the published clip. Motor GO was unavailable.

These are timing checks on visible image changes. The recordings
cannot verify a new program, a five-second hold, contact position or
the latency of a camera brake. No physical footage is bundled. Use a
local copy of the [pinned gallery](../../docs/reproduce.md) to reproduce
the readings with `python -m checks.motion.beam_gallery --gallery PATH`.
