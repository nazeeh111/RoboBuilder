# The same coding model, the same first choice and real trial footage

The post-failure controller saved four failed attempts against direct
feedback. It solved one more replay. The simpler hint based only on
pre-build scores solved **three more** than the fitted controller with
exactly the same number of failed tries. All of those comparisons are
retrospective. No physical fabrication cost was paid here.

## What the model could do

Qwen3 0.6B issued a call such as `run(B)`. Each anonymous letter selected
an entire eligible submission, including its motor program. Candidates
had recorded passes in the original simulator. We matched the inventory,
fabrication rules, candidate order, coding model, seeds and two-slot
resource ceiling within every task. The first call is byte-identical across
the four arms. After an unsuccessful physical try, the first candidate is
removed. A hint can be ignored. A measurement request consumes a slot and
is left unanswered. The model receives measured camera features. It cannot
view raw pixels or assemble an unfilmed combination.

The upstream control gets the simulation pass and the fact of failure.
Direct feedback adds the actual first physical video's motion statistics.
The fitted controller can also recommend a revision, discount predictions
or request an observation. The pre-build hint arm gets the same direct
observations and a suggestion from the pre-build predictor alone.

Each observation is the explicit physical trial numbered zero. There are
eight tasks, four held-out obstacles and five order seeds. The two cohorts
overlap. The strict one excludes metadata-only matches and files shared
with the early collection. Hardware, software versions, digests and
adjudication criteria remain fixed. See [the plan](../ARCHIVE_CODER_PLAN.md)
and [the trial identity audit](../trials/README.md).

## Matched first recordings

| Arm | Solved | False passes / attempts | Tries / success | Measure | Cost | Cost / success |
|---|---:|---:|---:|---:|---:|---:|
| Upstream control | 37 / 40 | 21 / 58 | 1.57 | 0 | 80.895 | 2.19 |
| Direct feedback | 35 / 40 | 23 / 58 | 1.66 | 0 | 80.835 | 2.31 |
| Fitted controller | 36 / 40 | 19 / 55 | 1.53 | 3 | 76.445 | 2.12 |
| Pre-build hint | 39 / 40 | 19 / 58 | 1.49 | 0 | 79.445 | 2.04 |

Across these 40 replays the first robot succeeded 22 times. The model
followed all 15 fitted revision hints and all 18 pre-build hints. Eight
calls per arm had a single option. The three unanswered measurements
are unfinished tasks. No episode selected a simulator adjustment. These
cases therefore cannot demonstrate that the controller correctly distinguishes
physical causes. The paired fitted-minus-direct success change was +2.5
percentage points with a 95% interval of −7.5 to +15 points. Failures per
task changed by −.100, interval −.200 to 0. Cost per task changed by
−.110, interval −.276 to −.003. Versus the upstream control the success
difference was −2.5 points, interval −7.5 to 0.

## Identical bytes and no early overlap

| Arm | Solved | False passes / attempts | Tries / success | Measure | Cost | Cost / success |
|---|---:|---:|---:|---:|---:|---:|
| Upstream control | 27 / 40 | 24 / 51 | 1.89 | 0 | 70.645 | 2.62 |
| Direct feedback | 26 / 40 | 25 / 51 | 1.96 | 0 | 70.625 | 2.72 |
| Fitted controller | 27 / 40 | 21 / 48 | 1.78 | 3 | 66.295 | 2.46 |
| Pre-build hint | 30 / 40 | 21 / 51 | 1.70 | 0 | 69.295 | 2.31 |

The strict set has 14 single-option calls per arm. The fitted-minus-direct
success contrast was +2.5 points, interval −7.5 to +15. It tied the
upstream control, interval −7.5 to +7.5 points. Intervals resample all
four obstacle groups together across arms. These are sensitivity summaries
of the finite archive. Repeated orders cannot create more physical designs.

## Replay

`python checks/archive_coder.py` rebuilds the prompts, grammars and
permutations, verifies each exact program and trial and checks the
[recorded ledger](report.json). All 134 distinct [model replies](completions.json)
are included. The calls took 192.64 seconds in the original run. Including
reuse, the two cohorts charge 229 and 201 logical invocations. None produced
invalid code. Each arm has the same 768 context and 96 generation-token caps,
two CPU threads, two slots and a maximum seven cost units. Realized use,
including token counters and unspent resources, is in the ledger. Each
attempt costs one plus pieces divided by 200 and 0.5 for a print. A reading
costs 0.2. These are proxy units.

[Locked code](https://github.com/nazeeh111/RoboBuilder/commit/98b060e0df72f4c3d58399254f0b3ff310abd894) ·
[Clean Linux run](https://github.com/nazeeh111/RoboBuilder/actions/runs/52288680815) ·
[Model](https://ollama.com/library/qwen3:0.6b) ·
[Runtime](https://github.com/ggml-org/llama.cpp/releases/tag/b13741)
