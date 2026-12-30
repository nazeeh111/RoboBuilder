# A timer or another reading?

This is a dry decision aid for one failed start on the raised G104,
E104 or T112 frame. Never connect it to a robot. It does not operate
a bridge, authorize a restart or certify a physical result. This is a
different setup from the 29-piece deck examples.

1. Check the installed frame against `frames/<frame>/ASSEMBLY.md`,
   `inventory.csv` and `3050/design.json`. All use 31 stock pieces, a
   25 mm gap, two L motors at level 6 and an initial 3.05 s brake.
   Count the installed pieces in your inventory. No print is required.
2. Use one fixed perpendicular camera. Measure horizontal distance
   from the foot of the panel to the beginning of the level landing,
   in mm. The supported view covers 375–440 mm and a 352 mm landing.
   Use a single red dot halfway between the two visible axle centres.
   The axle midpoint can be offset from the centre of the chassis.
   A centre-of-mass track cannot substitute for this measurement.
3. From GO, sample the horizontal location of the dot at 8 Hz in
   units of 5 mm relative to the foot, positive along travel. The
   line is the measured distance plus half the axle spacing plus 16 mm,
   rounded to 5 mm. The controller allows one frame for computation,
   then uses the first qualified slot. The earliest is 2.75 s.
4. Review any proposed change on paper. All timer files share the same
   hardware, wiring, gap and levels. If the first clip has no trigger
   by 3.875 s, the rule asks for a fresh reading on the retry. It cannot
   infer a retry time from a stall. If that new measurement times out
   or loses the marker, stop. A 4.05 s deadline is simulated only.
5. Read TEST.md. The reference checks cover stock Ramp 1 crossing.
   They cannot establish that a particular retry will stop. The earlier
   controller used a later minimum. A camera can still be too late.

## Rehearse without equipment

Use Python 3.12 inside this folder. No external packages or network are
required. The examples contain simulated positions up to each decision.

```sh
python3 control.py --example early
python3 control.py --example measure
python3 control.py --example measure --show-retry
python3 control.py --example lost
```

The early example is an important failure. The 2.75 s proposal passed
the stock gate and missed the 23° simulation. The measure example first
timed out, then the retry triggered a 2.75 s brake and held in the 32°
simulation. Neither is a prediction of how hardware will behave. The
lost example deliberately removes a marker reading.

## Review your measurements

Use one JSON object per line, starting at frame zero. Use null for a
missing position. Never interpolate or duplicate a missing frame.

```json
{"frame":0,"x_5mm":-22}
{"frame":1,"x_5mm":-18}
```

```sh
python3 control.py --frame G104 --crest-mm 430.642 --first first.jsonl
```

The fitted rule asks for another reading only after a timeout. If the
drive may differ on the next run, include `--watch` on both invocations
to request a fresh stream after any readable start. The measured motion
can change even when the first recording is clear. Both options block
an invalid first view.

Only if the first response asks for another reading, add
`--retry-file retry.jsonl` with a different independently obtained series.
The first and retry markers must be calibrated separately. A different
course, starting program, grade or layout requires a new study. Never
use these dry outputs as instructions to power a machine.
