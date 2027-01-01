# Predict a recorded change with one observation

This locks the details of the [reservation](PLAN.md) before evaluating
the 435 reserved logs. Development used 186 position records on the
ST3025, MD output 1 and one light 75 mm J288 setup. In development
the best simple method varied by motion. We chose the median with
residual transport as the primary forecast. It was better than the
plain median on the ST3025 and light J288 and tied on MD output 1.
Performance of the other outputs and configurations is unknown.

## Information and units

* Use every position intervention on the three assigned profiles.
  Sample on a fixed 100 Hz grid from 0 to 6 s. Interpolate within a
  recording. Hold a boundary value for at most 50 ms. Report missing
  data for power interruptions, premature termination or gaps over
  100 ms. Evaluate all other files for identity and role only. Count
  repeated trials with the same geometry and settings once per log
  and group by rig for uncertainty. Never pool processed copies.
* In each profile and rig, order gains by increasing P and D. The first
  complete observation at the lowest setting is the reference. We use
  every log at each different setting as a prediction target. Repeated
  low settings are never candidates. The MD-300 80 g entries on the
  same arm agree to within 0.01 g. Group by the output, nominal arm
  length in mm and nearest gram. Frames carry no names or scores.
* For transfer to a different geometry use the same profile at the
  100 mm bar with about 61 g on an MD output, or 75 mm and 55 g on the
  J288. Transfer uses the 157 mm and 4 g rig on the development ST3025.
  Exclude the source setup from that comparison. Supply just this
  source recording, new load geometry and gains. No later initial
  angle, timestamps, commands or observations. Each prediction uses
  the source command sequence. Report differences between commanded
  trajectories as a diagnostic after the decision. A response on
  another rig has a different causal interpretation from an exactly
  repeated intervention.
* Compare a perfect tracking assumption, carrying the observation
  unchanged, scaling the observed tracking residual by old P over new P,
  the nominal model, an independently fitted Coulomb and viscous model,
  one selected physical fit, the set median, and residual transport.
  Each fitter uses 48 points by 13 rounds per allowed recording. Give
  both the same simulator, trajectory and gain information. The
  single fit and set variants share the same search. Always report
  actual work. A simple rule has the same ceiling and spends less.
  No model receives the authors' fitted parameters.

## Decisions

Compute tracking error as mean absolute angular error over the whole
record with equal frame weight on the regular grid. Compare the change
in this error from the disclosed first recording. Report errors at the
recording and rig levels. Compare the forecast choice with the least
measured tracking error among available changed settings and with the
highest P, lower D on ties. No model gets to test a second candidate.
Record selected error, regret, successful recoveries after a missed
five-degree target, newly missed targets, and number of false passes.
Changing a gain spends no physical rebuilds. This comparison estimates
neither build savings nor safety. Report two- and ten-degree checks.

For uncertainty use the spread of the simulated alternatives plus a
floor based on training error. Form one historical score per residual
on development. Give each setup equal weight. Apply the resulting
residual distribution to the point estimate without refitting. Report
empirical coverage and interval width for nominal 90% tracking
intervals, predicted pass frequencies, Brier score and the frequency
baseline. These are extrapolations, with no exchangeability guarantee.
Use 4096 paired bootstrap resamples of complete setups within each
output type and report device-specific scores.

## Is another recording worth its cost?

For the same-rig comparison only, allow one of the other profiles at
the **same low setting**, on this rig. No target can ever be a probe.
The available alternative inputs are the commanded angles only. The
planner can request one measurement, or skip it. Use the same 16 models
and the same decision objective for every strategy. A changed setting
costs its expected tracking error, a stop costs five degrees, a
measurement costs 0.1 degree in this loss. This is a declared preference,
not a hardware expense. Value a measurement by the expected reduction of
the best decision loss, using distinguishability of the predicted traces.
Compare no measurement, first available in the fixed profile order, the
largest motion disagreement, and the decision rule. Evaluate the same
selected probe after charging its cost, even if a different query would
have worked. Keep unexpected observations as stops. Report requests,
stops, failed attempts and net loss. Never send a physical command.
