# Second pass after a counterexample

Our reviewer reproduced two identical failed motions that also matched at
the first 65° gauge. The single spring chosen for the press worked at 53°
contact and missed the hold at 59°. We knew this example and the 108 initial
grades when we changed the release check. They cannot establish improvement.

Freeze `challenge.py` before a new draw of 24 independent machines. Use
the four contact families from [the first comparison](RESERVE.md) with
new parameters, increased resistance bounds and an onset range of 50–59°.
Create an early and a late engagement per machine, matching a gauge halfway
from 50° to the target. Report violations of initial indistinguishability.
The primary comparison uses the **freely chosen gauge**. A secondary stress
test forces the same midpoint gauge for both rules. These simulated gauges
are noiseless, rounded to eight decimals. The planner still allows measurement
error. It receives a reply only after selecting a measurement.

Compare original acceptance to the new check using the exact same generated
programs. File both before grading. At the new check include every retained
free-stroke fit, endpoints, intermediate angles, torque extremes and where
gauge bands intersect the inventory's stated load bound. A single violation
vetoes a proposal. Prefer another already generated passing program, otherwise
stop. Charge the extra simulated trajectories explicitly. This is a finite
stress check with more verification compute. Neither more optimization nor
physical testing is allowed.

Count rescues, waste, stops, costs at a 40-unit miss charge, and paired
differences on whole machines by engine. Disclose null or negative results.
These are new instances of deliberately difficult constructed families,
without independent external validation.
