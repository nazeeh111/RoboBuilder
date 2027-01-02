# Optical measurement check

Use the three real [phone recordings from Atzingen](https://github.com/Atzingen/visao-computacional-fisica/tree/d0167834a4a071272845206812b5c7487a43b61d/videos)
only in a local checkout. No images or extracted tracks are redistributed.
The source describes camera timing, periods and the presence of a measuring
tape. We saw those summaries. We used `livre` for development and saw only
the opening calibration images of each `trena` view at 3 seconds. Reserve
the next eight seconds of those views before running the comparison.

With each calibrated pivot and a feature selected at 3 s, test the
colour-agnostic tracker on the full eight seconds. Compare to a separate
orange-centroid detector on the same resized frames. Fix all thresholds,
the visibility check and the code now. Also fit a damped oscillator to
the first four seconds of the track, predict the next four and compare to
holding the last reading. Report missing frames, disagreement and admission.
Timestamps are relative to the video stream. Sampling at 50 Hz repeats
some camera frames. Shared pivot and projection errors are invisible here.
A pendulum is a useful optical check. These clips have no motor commands
and cannot validate an actuator, a design change or robot transfer.

```sh
python -m checks.joint.films path/to/videos --out out/film-check.json
```

## What happened

Both nominal reserves failed the original admission test. We kept those
[original counts](film-original.json) from the [frozen tracker](https://github.com/nazeeh111/RoboBuilder/commit/40f870e9db423205f14169d9f2bdd3ff857e4e31).
Inspection showed that a fixed radius lost the bob when perspective
moved it a few pixels. A revision searches five nearby radii and rejects
persistent drift. Its [scores](film-revised.json) on those same films
are developmental. Angles are in degrees.

| View | Original matches / 401 | Revised matches | Revised mean disagreement | Four-second forecast error | Hold last sample | Admitted now |
|---|---:|---:|---:|---:|---:|---|
| livre | 401 | 401 | 0.136 | 0.877 | 9.173 | Yes |
| trena | 254 | 401 | 0.122 | 0.793 | 16.801 | Yes |
| trena vertical | 211 | 393 | 0.121 | 0.666 | 13.464 | No |

The last row shows why agreement on detected frames alone is insufficient.
The oscillator forecast is a separate diagnostic, even when the record
is withheld from the joint planner. Using a deliberately mislocated
pivot on the first movie also blocked admission.

For a full path check, our [rendered stall](../../examples/joint/lift.mp4)
was generated with a rigid Box2D link and rendered fastener, lighting and
sensor noise. On this example all 94 frames were tracked with mean absolute
angle error 0.061° and maximum 0.185° against the simulated shaft.
This verifies the optical path on one known scene. The CSV and video
decisions can have different commands. The interactive results use the CSV
commands only. Recheck with a clean Box2D source, Pillow and FFmpeg.

```sh
python -m checks.joint.movie --check examples/joint
```
