# Matched coding-model comparison

This is a new test following the two virtual studies. No new hardware is involved.
Commit the protocol and runner before generating test outcomes.

Use the local Qwen3 0.6B GGUF with SHA-256
7f4030143c1c477224c5434f8272c662a8b042079a0a584f0a27a1684fe2e1fa.
Run llama.cpp b13741 on CPU, two threads, temperature 0.7, a 768-token context,
96 generated tokens per call and no external tools. Record only emitted programs,
token counts and timing. Weights and executables stay outside the project repo.
The same small model writes a constrained robot program in every arm. It has
no image encoder. Give video as measured camera motion and its failure category.

The design language contains 16 previously compiled hardware and timed command
sequences. The grammar does not mark their verdicts. All designs use stock
and the same rules. Replay a MuJoCo verdict only on exact design bytes, using
the unchanged official judge already run on all 16. Allow at most four model
calls, four three-trajectory checks, two attempts and one diagnostic per episode.
For a rejection show the model the simulation failure and remove the rejected
source program. For an observed failure remove the attempted source. The first
model call, random seeds, grammar and stock are shared. Reuse identical calls
physically but charge them logically to each arm.

* Upstream-order control gets simulation feedback alone, then a fresh proposal
  under the remaining budget. The paper's full agent sandbox is not reproduced
  by this finite coding language.
* Direct feedback adds a reading of the first attempt's virtual camera.
* Active feedback also prices an extra reading and updates a fixed bank of
  64 worlds. It may stop, suggest a hardware revision or suggest a new program
  for the same hardware. The coding model remains free to choose.

Reserve ten new ramp configurations and five repeats from split.json. With
Python Random seed 696173 draw each cell's grip, power, latency, lip and
landing shortening from 0.62–1.02, 0.80–1.11, 0–110 ms, 0–4 mm and 0–38 mm
uniformly, in that order. Repeat with seed string 'coder-v1/{cell}/{seed}'
using independent ±0.02 grip and power, 0.018–0.061 drag, ±6 mm start and
10% assay noise as in active.py. Do not use these outcomes for further tuning.
All arms receive the same hidden operating conditions. Cluster uncertainty at
the ten-cell level and report paired contrasts, missing data, resources used
and model output failures. Use the ACTIVE_PLAN costs. A loss on zero or one
trial can save chassis and still be an unsuccessful task. Never count
a program-only retry as a new physical assembly.

These are synthetic cross-engine challenges on one ramp. They measure a
lightweight coding model in a bounded grammar, not the paper's unconstrained
frontier agents or any newly fabricated robot.
