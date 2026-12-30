# Does the same latch work during a running full simulation?

The prefix experiment is complete. A rendering pilot at stock settings
read 24 usable samples and chose a 3.00 s brake. It has not seen any of
the next 16 cases. Keep `forge/repair/latch.py` as frozen in 1d069a1.

Use a fixed camera with one virtual red sphere between the right wheel
hubs. The sphere is drawn only in the scene and has no mass or collisions.
Neutralize red surfaces in the render. Read actual scene pixels instead
of using a simulator state variable for the decision. This is a known
camera model, without unmodeled exposure, marker mass or motion blur.

Supply each 320 by 180 RGB image to a fresh process with no access to
simulator state, files after startup, future frames, clock commands,
study labels or networks. The inputs are the known projection and one
image per 125 ms. A latched response sets the time of the one unissued
brake in the simulated robot. Reject any branch already fired. Keep the
stock dynamics, scoring, altered-command delay and IR delivery model.
For an unreadable frame, invalidate the action. The test rig retains a
4.05 s deadline and must award no credit to an invalid feedback trial.
Mask the fourth sample on a separate negative control to test this.
Collect further movie frames for illustration only after closing the
decision. The simulated time used to process an image is fixed by the
experiment. No real-time guarantee is tested here.

Replay all 17 previously observed full settings. Also render a matched
3.85 s nominal timer for illustration. In the separate prospective sample
draw 16 settings with `shuffled` from the brake experiment, seed
`camera-feedback/1`. Drive scale ranges from 0.93 to 1.13, post-start
delay from zero to 125 ms, and lateral offset from −1.5 to 1.5 mm.
Use the same renderer and standard 3.05 s d2 program in a second,
matched run in every new setting. The timer has the same measurement
opportunity but never changes its timing in response to the images.
Score all fresh pairs with the same 100 Hz five-second hold and
disclose non-completions. Use a 4,096-resample paired interval.
Keep the replays and new pairs separate. No assembly or bench trial.
