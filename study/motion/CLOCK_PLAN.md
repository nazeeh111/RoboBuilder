# Try to explain away 67 apparent rescues

The [first comparison](slope.json) is complete. Of its 67 failed
starts, a live trigger with the actual ramp drawing held 67. Replacing
the reference drawing changes the earliest permissible brake on all
but one of the new configurations. A cheaper explanation is that
every early time would have worked. A second possibility is that the
drawing alone determines a useful fixed timer. Neither requires a
full bank of simulations on every new video.

## Retrospective check

In the original 67 failures, blindly choosing the first timer at least
125 ms after the observed crossing from **all eleven** times would give
the same command as the live measured rule on 60. This is known. Run
the unrestricted live clock for all 67, online, without importing their
retry outcomes. Also compare the first reading on the measured window
and a fixed central time. Apply these extra checks separately from the
precommitted contrasts. Do not use these additional outcomes for tuning.

## Fresh stress test

Before generating more starts, keep the six drawings, two frames,
initial timer, two possible attempts, landing check, 8 Hz camera,
reference computation and all eleven times of [the first plan](SLOPE_PLAN.md).
These configurations are now known. Reserve **eight new independent
settings per drawing**, shared across both layouts. Use the existing
stratified shuffle with seed `clock-stress-v1/` and the nominal angle
in tenths of a degree. In paired first and retry columns in that order
draw a power multiplier in [0.85, 1.20], command delay in [0, 0.20] s,
lateral displacement in [−0.003, 0.003] m, origin error in [−2, 2] px
and scale error in [−0.025, 0.025]. Reverse odd views. Do not change
the reference panels, simulation parameters, camera optics or clock
after seeing any result. These are synthetic stress ranges, with no
claim of measured frequencies on real hardware.

Deposit all first observations and actions before running alternatives.
On the same 3.05 s starts compare at most one retry. Preserve all
unreadable starts, delays, refusals and divergences.

| Arm | Information and choice |
|---|---|
| Repeat | 3.05 s again |
| Direct | Adjacent timer from the first film as before |
| Centre | No film needed. Use the qualified time nearest halfway between the earliest and latest measured three-hold times. Resolve equal distances toward the earlier one. |
| First | Apply the measured three-hold menu to the first trigger. With no timely slot, withhold the retry. |
| All | Live clock, all eleven times without any eligibility screen |
| Stock | Live clock, stock three-crossing screen |
| Drawing | Live clock, measured three-crossing screen |
| Hold | Live clock, measured three-hold screen |

Every live rule sees only its current movie up to the event, the
measured line and the indicated set of times. No future state, ground
truth, settings or test results. Use the first admissible time at
least one frame after detection. Invalid or late readings earn no
credit. Count the effort of attempted observations. Cache byte-equal
arms only within the same case and charge every use. Keep the unchanged
policies at the same upper resource limits. List the actual screens
required as well. No model calls or replacement parts. The unscreened
rule is a simulation control with no authority to issue a build.

The primary question is whether drawing-based admission adds any
rescues over simply allowing the full clock on the new settings.
Secondary questions compare a camera against the first film, a central
timer, the original repeat and the stock screen. Report observed paired
wins and losses, three-hold restrictions, counts of successful starts,
missing or late signals, crossings without a hold and effort per success.
Use the same cost assumptions and 4,096 paired setting resamples within
angle as before. The new stress test and the retrospective exercise
have different purposes and denominators. Never pool them or present
a difference as physical evidence.
