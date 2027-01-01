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
