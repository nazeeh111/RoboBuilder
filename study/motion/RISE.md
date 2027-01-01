# A ruler saved exchanges and lost rescues

**The extra measurement did not improve both goals.** On 49 simulated
failures, it removed 11 wheel exchanges and six unsuccessful assemblies
compared with using the timeout alone. It also lost six rescues and
gained one. The missed rescues are part of the result.

[Plan](RISE_PLAN.md) · [First choices](rise-first.json) · [Restarts](rise-retry.json) · [CSV](rise.csv) · [Results](rise-results.json)

The two M drives and four-wheel intervention come from [Mount](MOUNT.md).
The six ramp settings per drawing and six drawings were new. The
predeclared primary endpoint required five seconds of wheel-centre
support and a final-second height within 1.6 mm of the installed radius.
This changed no first-run credit from the earlier endpoint. Of 72 starts
23 held. Both frames had a common condition in each of the 36 settings.
Twenty-five settings contained at least one failure.

## What the extra measurement buys

On a valid first detection, leave the assembly alone and watch the retry.
On timeout ask for one vertical rise reading. The simulation supplies
rounded mm with hidden ±2 mm error before rounding. Use a ±3 mm allowance.
Below 197 mm keep the tyres. At 203 mm or above compare the smaller set.
In between, ask for better evidence and withhold the retry. Charge every
reading, even when no action follows. No hidden true height is available
to the chooser. On a physical robot the user must first check both motor
mounts, gears, wiring and clearance with power isolated.

| Method | Rescued / 49 | New builds | Failed changes | Unsuccessful builds | Tests / hold | Total cost | Cost / hold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Repeat | 10 | 0 | 0 | 39 | 3.67 | 81.8 | 2.48 |
| Direct video | 8 | 0 | 0 | 41 | 3.90 | 81.8 | 2.64 |
| Watch original | 18 | 0 | 0 | 31 | 2.95 | 86.7 | 2.11 |
| Always exchange | 31 | 49 | 18 | 67 | 2.24 | 125.9 | 2.33 |
| Exchange on timeout | 30 | 35 | 15 | 54 | 2.28 | 114.7 | 2.16 |
| Measure on timeout | 25 | 24 | 13 | 48 | 2.46 | 108.5 | 2.26 |

The measurement arm paid for 35 ruler readings at 0.1 unit and 46 extra
camera observations. Three decisions withheld a retry. Removing the
ruler charge lowers total cost to 105.0 units. All other arms used 121
tests. The measurement arm used 118. It counted 15 simulated crossings
that failed the hold across all attempts. Timeout counted 17. The
[full result](rise-results.json) includes all divergences, lost cases,
costs, missed slots and the absolute-height diagnostic.

The primary paired difference was **−10.2 percentage points** in
rescue rate, with a 95% range of **−20.0 to 0.0**. The changes in new
builds, unsuccessful builds and total cost had ranges of −17 to −5,
−11 to −2 and −11.4 to −1.5 respectively. Each of 4,096 resamples
keeps the two layouts together within a drawing. The study set no
equivalence threshold. The chooser also incurred **17 more unsuccessful
builds** than timing alone. If assemblies are scarce, the strongest
low-build result here is watching the original drive. Do not treat
a high ramp reading as a prediction of success. All outcomes are
simulation only.
