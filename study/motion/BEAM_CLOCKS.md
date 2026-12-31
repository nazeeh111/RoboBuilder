# Motor name mapping before retries

The shared recorder initializes the brake check with the L-drive names
`motor_f` and `motor_r`. In the D112 parts list those motor objects
are `front_motor` and `rear_motor`. The initial call to `measure`
mistakenly marked 16 pairs of events late or missing. The simulator did
deliver both. Its poses, motor events, deadlines, goal times and camera
observations are preserved.

Before generating any retry, [replay the stored wheel positions](../../checks/motion/beam_record.py).
First reconstruct the acquisition result with the camera rig's raw
motor names. Require equality to every stored value. Then map the
D112 front and rear names one to one to the two roles used by the
containment checker. Keep the recorded event times exactly. Only the
`brakes_in_time` flag may change before reapplying the hold criterion.
No other window field may differ.

This changed the first credit of ten D112 starts. The remaining six
had failed other checks. There were **26 holds and 46 failures** in
the 72 starts after mapping. Only those 46 failures receive any
alternative. Apply the same rule to all methods and retain the native
verdict at `native_hold` for every affected row. The [first deposit](beam-first.json)
records the original batch digests. Removing the mapping must exactly
reproduce the originals including their error. The frozen acquisition
code and both camera policies remain unchanged.

A support record is referenced by the SHA-256 of its 501 rows of
little-endian 64-bit floats. Each row has time and four triplets of
wheel-centre positions in metres, ordered front right, front left,
rear right, rear left. The compressed files use byte shuffling
followed by zlib and Base64. Recovery, checksums and the complete
stop calculation run with `python -m checks.motion.beam_record`.
Missing windows, unsupported brake names, altered observations or
scores and silent changes to the original records fail the check.
