# Reproduction from a clean checkout

## Open the offline workshop

For the released files, Python 3.9 or newer and its standard library
suffice. GitHub's source ZIP works for this step. Run from the extracted
project folder. Use a fresh destination each time.

```sh
python3 -I checks/offline.py --out out/Offline --zip out/RoboBuilder-Offline.zip
```

Open `out/Offline/index.html` in a current browser with H.264 support.
For another computer, copy and unzip `out/RoboBuilder-Offline.zip`
and open `RoboBuilder/index.html`. The command checks all 16 archives
against their committed SHA-256 lists and verifies the start page's
destinations. It does not fetch media or run the controller. All
programs, print meshes, guides, license notices and evidence in
those archives stay in their own folders. The browser needs no server.
These integrity checks leave simulation and physical validation separate.

![The offline workshop with the repair desk, assembly guides and evidence readers](figures/offline.jpg)

## Runtime

Use the public repository's current main branch. Commands assume a POSIX shell in the checkout. Use fresh output directories. No secret, provider account or bench is needed for recorded replays.

```sh
git clone https://github.com/nazeeh111/RoboBuilder.git
cd RoboBuilder
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python checks/pin.py
python -m unittest discover -s checks -p 'test_*.py'
```

The exact simulator uses Python 3.12, MuJoCo 3.12.0 and NumPy 2.5.3 on Linux. C++17 is required for the stress engine. The repository includes the original [pinned dependency list](../pyproject.toml). Run from the checkout so the extra modules can find the reference data and templates. The project does not install model weights.

For the recorded evidence and preverified builds on macOS, use the smaller installation in [the README](../README.md). The author's Linux agent sandbox uses Bubblewrap. This extension's offline model generates strings from a closed grammar and executes none of the strings as shell or Python. For the full upstream harness and its own CLI prerequisites, follow [usage](usage.md).

## Replay the repair experiments

Use a full clone from [the public repository](https://github.com/nazeeh111/RoboBuilder).
The [motion study](../study/motion/README.md) gives the reservation history,
information boundaries and fresh-simulation commands. The fast path checks
stored ledgers and the actual offline downloads with no device access.

```sh
python -m checks.motion.replay --scores-only --out out/motion-scores
python -m checks.motion.distribution
python -m forge repair --case deck02/283 --mode motion --out out/rails
python -m forge check-repair out/rails
```

Use `python -m checks.motion.distribution --build out/new-release` to
regenerate all eleven downloads, including the desk, the P and V
drives, the B88 comparison and the study archive.
Different H.264 encoders and ZIP libraries may change file bytes.
The archive verifier independently checks the source, decoded tracks,
schedules, part geometry, instructions, evidence and checksums.

## Review the original rope failure

```sh
python -m forge investigate --out out/Stored --zip out/Investigation.zip
GALLERY="$PWD/out/gallery"
python -m forge replay --gallery "$GALLERY" --out out/discrepancy.json
python -m forge investigate --gallery "$GALLERY" --out out/Rope
cmp out/Stored/designs.csv out/Rope/designs.csv
cmp out/Stored/results.json out/Rope/results.json
cmp out/Stored/sensitivity.json out/Rope/sensitivity.json
```

Open `out/Rope/index.html`. The first command needs no network.
The second fetches the pinned public gallery if the directory is
absent. The third needs Node 22 or newer and an FFmpeg decoder.
It verifies the original clip, remeasures it and requires the exact
archived coordinates. See [the limited evidence for a model
change](../study/cause/README.md). Never reuse a physical outcome
after changing a motor schedule.

## Choose a build and check later failures

In [the measured ramp example](commission.md), the first call asks
for the rise. The other three give a stop, a fixed brake and a camera
brake. Inspect `DECISION.md` in each folder.

```sh
python -m forge commission examples/landing.json --out out/Question
for rise in 179 218 237
do
  python -m forge commission examples/landing.json --rise-mm "$rise" \
    --out "out/Ramp$rise" --zip "out/Ramp$rise.zip"
  python -m forge check-commission "out/Ramp$rise"
done
python out/Ramp218/kit/control.py --dry-run
python -m checks.motion.commission_challenge --out out/test-ramp
cmp out/test-ramp/commission.csv study/motion/commission.csv
cmp out/test-ramp/commission-results.json study/motion/commission-results.json
```

The separate [fourth drawing](commission.md#simulate-a-different-drawing)
needs fresh simulation. The [full replay](../study/motion/REPLAY.md)
checks the ordering of choices and outcomes against Git history.

## Replay the preloaded camera

The preloaded programs use stock parts and the same 25 mm start gap.
All clips below are simulated. Use `--first` to diagnose a failed
start. Omit it when checking a separate restart. Samples are at 8 Hz
in a 320 × 180 view.

```sh
python -m forge preload --frame P88 --out out/NewP88 --zip out/NewP88.zip
python -m forge check-preload out/NewP88
python out/NewP88/control.py --dry-run --first \
  --video study/motion/p88-start-SIM.mp4 --points 181.2245 72.97825 256.03408 72.97825
python out/NewP88/control.py --dry-run \
  --video study/motion/p88-guard-SIM.mp4 --points 182.60721 72.37753 255.10366 72.37753
python -m forge preload --frame P96 --out out/NewP96 --zip out/NewP96.zip
python -m forge check-preload out/NewP96
```

For P88 the first command reports no trigger. The second selects 2.75 s
using only the first 21 samples of the retry. P96 keeps 3.05 s on
the paired restart. See [all six calibrations](../study/motion/preload-films.json)
and [the builder workflow](wheel-camera.md). Browser exports store the
observed prefix and file hashes. The dry player can recheck both.

```sh
python -m forge passage --example pace --out out/B88 --zip out/B88.zip
python -m forge check-passage out/B88 --video study/motion/passage-launch-SIM.mp4 \
  --retry-video study/motion/passage-watch-SIM.mp4
python out/B88/control.py --dry-run
python -m forge passage --design out/B88/before.json \
  --video study/motion/passage-launch-SIM.mp4 --camera examples/wheel-start.json \
  --retry-video study/motion/passage-watch-SIM.mp4 --retry-camera examples/wheel-retry.json \
  --out out/B88fromVideo
cmp out/B88/design.json out/B88fromVideo/design.json
python -m forge passage --example joint --out out/Inspect
python -m forge passage --example joint --intact --rise-mm 211 --out out/Exchange
python -m forge check-passage out/Exchange
```

The last example assumes a hypothetical intact chassis and a 211 mm
reading for the software demonstration. Do not infer either from the
film. The supplied wheel map is a dry fit exercise. With real recordings,
report a rise only after inspecting a timeout. A count file must include
installed pieces. The B88 verifier requires the same file hashes and
the same decision at every tested placement. It reports decoder rounding
differences in pixel brightness separately.

## Compare the V drives

[Run the two V96 recordings](../study/motion/APPROACH.md#what-a-builder-can-use)
for a screened request and a stop. V88 uses the same command with
`--frame V88`. To inspect the research comparisons, generate
`Approach.html` and open it locally. The films are embedded.

```sh
python -m checks.motion.approach_view --out out/Approach.html
python -m checks.motion.approach_report --out out/paired
cmp out/paired/approach.csv study/motion/approach.csv
node checks/motion/locate_controls.cjs
python -m checks.motion.locate_report --out out/tracked
cmp out/tracked/locate-gallery.csv study/motion/locate-gallery.csv
```

## Recheck timing and tracking

```sh
python -m checks.motion.pixel_parity
python -m checks.motion.timing_audit --out out/TimingAudit.html
python -m checks.motion.unused --out out/menu-check
python -m checks.motion.prefix --out out/prefix-check
```

The first command replays the same inputs in JavaScript and Python.
The timing audit is for inspection after scoring. It contains the other
programs' outcomes. Keep it separate from the controller. Commands
for fresh Linux acquisition are in [the study guide](../study/motion/REPLAY.md).

With a checkout of the public gallery at revision
`ce606cd11281edab7dc90966fa21b02cc3a639a4`, set `GALLERY` to its path.
These commands read the actual films from that directory. Output
contains derived measurements only.

```sh
python -m checks.motion.hub_test --gallery "$GALLERY" --out out/first-tracker
python -m checks.motion.return_test --gallery "$GALLERY" --out out/two-anchors.json
python -m checks.motion.beam_gallery --gallery "$GALLERY" --out out/line-check.json
```

## Replay two camera recordings

From the repository root, extract the [retry kit](../builds/repair/Restart.zip)
or regenerate it in a fresh folder as below. The first G104 film times out.
Only then provide the separate, independently calibrated retry. Both are
synthetic. Compare `out/Ask` with `out/Answered`. The decision uses
only the prefix up to the first trigger or deadline.

```sh
python -m forge.repair.restart --out out/FreshTiming --zip out/FreshTiming.zip
python -m forge retry --design out/FreshTiming/frames/G104/3050/design.json \
  --video study/motion/arrival-SIM.mp4 --setup examples/retry.json --out out/Ask
python -m forge retry --design out/FreshTiming/frames/G104/3050/design.json \
  --video study/motion/arrival-SIM.mp4 --setup examples/retry.json \
  --retry-video study/motion/trigger-SIM.mp4 --retry-camera examples/retry-camera.json \
  --out out/Answered
python -m forge check-retry out/Answered --video study/motion/arrival-SIM.mp4 \
  --retry-video study/motion/trigger-SIM.mp4
```

The two camera settings live in [the first setup](../examples/retry.json)
and [the retry calibration](../examples/retry-camera.json). To compare
always watching with asking only after a timeout, set `"watch": true`
in a copy of the first setup. A frame with an invalid marker cannot
justify a change. [What the two tapes measure](repair.md#time-a-retry-on-a-raised-drive)

## Run the recorded comparisons together

```sh
python checks/reproduce.py --out out/verified
```

This runs without model weights, paid APIs, hardware, downloaded recordings
or a fresh MuJoCo installation. Use the small installation from the
[README](../README.md#rebuild-and-replay). The checker rebuilds the stock
guide, runs its dry controller, tests a restricted bin, replays the rope
failure, checks submitted programs and recorded outcomes, refits the frozen
models and replays coding decisions. It also decodes the eight generated
MuJoCo clips. The C++ compiler runs during the stock build.

Read `out/verified/verified.json` for a receipt. Each stage has its own
local log. The full ZIP byte comparison is reported separately. The design,
commands, inventory and assembly files must match. Cross-platform archive
and floating-point differences may affect the complete ZIP. The viewer
is `out/verified/evidence.html`. Use a fresh folder after a failed
verification so its diagnostics remain available.

To repeat the live source-video check, first use
`python -m forge replay --gallery out/gallery` to obtain the pinned source
gallery. Run the checker again with `--gallery out/gallery` and a new
output directory. Replay of a recorded verdict is separate from a
fresh historical self-test. All original disagreements remain visible.

## One portable package

```sh
python -m forge workbench --out out/Workbench --zip out/RoboBuilder.zip
```

Open `index.html` after extraction. The four guides, four simulated camera cases, measurements and numerical studies work offline. The archive includes its own per-file digests. The guide generation and camera encodings are reproducible computations. Exact MP4 bytes can vary between encoders. Only simulated clips are included. For one case at a time see [the lab commands](lab.md).

## Build and print

```sh
python -m forge build --out out/Ridge96 --zip out/Ridge96.zip
python -m forge build --variant ridge112 --out out/Ridge112
python -m forge build --variant star8 --out out/Star8
python -m forge build --variant rope --out out/RopeRetest
python -m forge verify out/Ridge96
python -m forge design examples/limited.json --out out/from-bin
python -m forge screen examples/task.json --out out/search
```

A recorded verdict is valid for the entire submitted file, motor program included, and the declared course and rules. Retiming a command invalidates that cache. On Linux the following runs the original judge again and compares the actual compensated STL to an independent export by CadQuery.

```sh
python -m forge build --rerun --out out/Ridge96-fresh
python checks/printed.py
python checks/physics.py
python checks/observations.py out/Ridge96
```

Run `RB_SUITE=rope python checks/physics.py` for the old-rule discrepancy and `RB_SUITE=shortlist` or `RB_SUITE=diversity` for their respective candidate sets. No registered hardware is contacted. The authors' ten-course test is `python tests/selftest.py --quick --workers 1 --out out/selftest`. It returned **8 of 10** on our [reference run](../study/reference/README.md). Two historical acceptances failed on a second runner as well. Run `python checks/reference_drift.py` for their full historical checks and targeted repeats. Use `python checks/reference_audit.py` and `python checks/unstable.py` to replay the physical join and exclusion sensitivity offline. With the pinned Ubuntu CPU runtime, `python checks/model_runtime.py --unstable` regenerates the changed model requests. The workflow inputs are `reference`, `drift` and `unstable` respectively. Reproducing their complete leaderboard with four paid frontier agents is outside the local experiments.

## Test the controller without a device

`python checks/bridge.py` compiles the unchanged Arduino sketch with
[host adapters](../checks/host) for serial input, pulse capture and
delay. It loads the four released motor programs and passes the
controller's actual bytes through the sketch parser. A virtual clock
charges the captured pulse lengths and repeat gaps. The check verifies
the output levels, channel, repeat count, event times, brake window and
final float. It exercises dry-only references only in memory.
There is no device discovery or port argument.

The optional Linux check uses a new pseudo-terminal in the same process
and [pySerial](https://pyserial.readthedocs.io/en/latest/pyserial_api.html).
It adds a check of serial framing and full writes. Run it with the
following commands. The manual release job also runs it.

```sh
python -m pip install --only-binary=:all: pyserial==3.5
python checks/bridge.py --serial
python -m unittest checks.test_player
```

The fault cases inject incomplete frames, short writes, cancelled
countdowns and delayed wake-ups into the Ridge 96 schedule. A successful
test cannot establish actual USB latency, IR transmission, delivered
motor speed, braking force or stopping distance. See the
[physical evidence requirements](transfer.md).

## Original broker and rendered video

Run `python -I checks/camera_bundle.py` and `python checks/cameras.py`
to verify the eight recorded synthetic clips and both exact commands.
The first check uses only the standard library. The second decodes the
clips. Open `out/Workbench/cameras/index.html` for synchronized playback.

On a Linux system with the full installation, Xvfb and software OpenGL,
use `MUJOCO_GL=glfw LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a python checks/harness.py`
to repeat the Cross task calls, submissions, camera recording, virtual
feedback, revision and stress probes. The manual workflow input
is `harness`. The original broker requires Unix sockets. Only the literal
upstream CLI tool commands run. This path requires no paid agent, device
or model downloads. New renderer bytes can vary. The [pinned
evidence](../study/harness/README.md) remains unchanged.

To check all 16 coding programs against the original command-line
client, run `python checks/broker_replay.py`. This uses the
[recorded native checks](../study/coder/README.md). For fresh rendering
in a separate Linux directory, run the following.

```sh
LIBGL_ALWAYS_SOFTWARE=1 MUJOCO_GL=glfw xvfb-run -a python checks/broker_replay.py --simulate --out out/new-cross
```

The manual workflow input is `broker`. It records only numerical
decisions and contact sheet hashes. The 40 trajectories and 16 actual
simulation charges are independent of the number of logical reuses in
the comparison. Re-rendered image bytes can depend on the renderer.

## Check wheel support after goal credit

`python checks/containment.py` replays the selection and acceptance
calculation on the saved wheel measurements. On Linux run
`python checks/containment.py --simulate --out out/new-stops` to simulate
the full trajectories. The manual workflow input is `stop`. Every accepted
program gets four selection cases. The selected one and original program
each get four separate checks. `--workers` accepts 1 to 4, default 2.
The upstream judge, parameter file and reported crossing remain intact.

## Replay the measurement choice

`python checks/preflight.py` regenerates the fitted table from the four
prior operating points and all conditional decisions without consulting
the new ramp outcomes. It verifies the saved decision digest, then scores
the chosen programs and rechecks every count and interval. Open “Is one more
measurement worth it?” in `out/verified/evidence.html` to vary the reading
noise and see the margins in each setting.

With Linux and the full simulator, run
`python checks/preflight.py --simulate --out out/new-preflight` on a
new path. This checks the extra program, generates 20 level-ground rolls,
writes `decisions.json` before running the 48 test trajectories and
writes `record.json` and `report.json` afterward. The corresponding
manual workflow input is `preflight`. The prior screen on the original
two programs is reused. This is a [simulator study](../study/harness/README.md#can-a-short-roll-predict-when-to-brake).
It neither launches a robot nor requires coding model weights.

## Historical evidence

```sh
python -m forge replay --out out/rope-recorded.json
python -m forge replay --gallery out/gallery --out out/rope-observed.json
python -m forge report --gallery out/gallery --out out/evidence.html
python -m forge compare --out out/historical.json
python checks/audit.py
python checks/clip_index.py out/gallery
```

The first replay uses the stored motion numbers and judge record. The second pins the original project page at `ce606cd`, checks clip digests and samples the actual simulation, original attempt and retest. The optional report links locally to the supplied gallery directory. Keep it in place when opening the HTML. Without a gallery the report remains a self-contained numerical viewer with links to the source. Clip comparison permits small decoder rounding differences. `RB_FFMPEG` can name a compatible local FFmpeg. The data records came from an offline FFmpeg 8.0.1 software decoder.

`python checks/evaluate.py --gallery out/gallery` also checks every reserved pair. It requires exact aggregate signal equality and will flag decoder drift instead of overwriting records. `python checks/catalog_matrix.py` audits static library coverage separately after evaluation. The library search must not be used to tune the locked predictor.

To run the same friction contrast, use `python checks/contact_probe.py development` and then `python checks/contact_probe.py reserved` in separate clean output trees. The input designs and contact coefficient changes are pinned in [the protocol](../study/CONTACT.md). Log variation in timing is expected.

## Individual recordings

The secondary analysis uses the authors' [public trial tables](../study/trials/CREDIT.md). The offline commands regenerate the attempt ledger, test equal starts, score forecasts on a different robot and reproduce the common-coder comparison. Results use only observations for the selected historical design and exact motor program.

```sh
python -m forge attempts
python checks/matched.py
python checks/crossbuild.py
python checks/archive_coder.py
```

For a fresh download use a Linux checkout with the full dependencies. The first command below installs a table reader for the optional data audit. It does not execute dataset code. The second checks a pinned dataset revision, both Parquet files, video hashes from the file tree and identities of the complete referenced designs. The third checks the raw rope design. The fourth verifies and decodes approximately 1.39 GB of original footage and runs the official simulator on the retest. All raw downloads go under ignored output directories.

```sh
python -m pip install --only-binary=:all: pyarrow==22.0.0
python checks/acquire_trials.py
python checks/rope_source.py
python checks/native_video.py --rerun
```

There are 29 held-out try-zero recordings and six development rope videos. The per-file size ceiling is 512 MiB. If a single download is interrupted, preserve the rest, inspect the partial output and rerun with the same directory. A single known ID can be checked with `--only benchmark/L2/bumps/gpt-6-astra/try_0`. The first full acquisition hit the old 128 MiB ceiling on this clip. We checked the one-file retry and reran the entire acquisition from scratch.

## Simulation and local model

```sh
python checks/virtual.py out/virtual
python -m forge.active
python checks/coder_replay.py
python checks/rescue.py --out out/conditional
python checks/diagnosis.py
python checks/results.py
python checks/portability.py
```

The first two commands regenerate the six-program and active trials from the native C++ solver. Platform floating-point differences can change threshold decisions, especially marginal stalls. Keep the observed result and investigate any drift. The remaining commands reconstruct the recorded coding sessions without a model, independently recount experiment and chassis costs and replay the second CPU run. Raw per-program results remain in [study/coder](../study/coder). The measured launch times in the model cache belong to the original runtime.

A fresh coding run requires an operator-supplied local Qwen3 0.6B GGUF with SHA-256 `7f4030143c1c477224c5434f8272c662a8b042079a0a584f0a27a1684fe2e1fa`. The original experiment used the locally installed Ollama qwen3:0.6b weights through [llama.cpp b13741](https://github.com/ggml-org/llama.cpp/releases/tag/b13741), with no server or network inference. Neither weights nor binaries are redistributed. Set `RB_GGUF` and `LLAMA_COMPLETION` to absolute file paths. Use a new, empty directory for an actual new run. An interrupted run can resume with the same directory. Only completed calls with matching prompt, model, grammar, seed and arguments are reused.

```sh
python -m forge.coder --live --out out/new-coder
python -m forge.coder --out out/new-coder
```

The first command generates virtual trials and local completions. The second replays them. New inference can differ with hardware and runtime, while stored responses make the ledger replay exact. The CPU runtime uses two threads. One timed-out local invocation during the conditional follow-up produced no complete program. Its process deadline was extended from 240 to 1200 seconds, leaving the token, model, seed, grammar and resource protocol unchanged. A timeout is not a successful trial.

Use `python checks/rescue.py --live --out out/new-conditional` for a
fresh [conditional comparison](../study/rescue/README.md). It seeds
the response store with identical recorded calls from the first Mac
study and computes the missing calls locally. For a fully independent
CPU replay from an empty response store, use
`python checks/portability.py --live --out out/fresh-cpu`.
The diagnostic script is an after-the-fact audit of both saved experiments.

A fresh run of the [physical menu study](../study/archive-coder/README.md) uses the same local runtime variables with `python checks/archive_coder.py --live --out out/new-retrieval`. It generates only anonymous calls to whole archived designs. The Linux-only helper `python checks/model_runtime.py` can fetch the pinned public GGUF and Ubuntu CPU binary into `out/dependencies`, hash both, and run this comparison offline. Add `--replicate` to repeat the two virtual studies with an isolated cache. These two optional operations are also available as manual workflow inputs `retrieval` and `replicate`. No weights or executables are distributed. [Runtime source](https://github.com/ggml-org/llama.cpp/releases/tag/b13741) · [Ollama model](https://ollama.com/library/qwen3:0.6b)

## Follow-up recordings

`python checks/redesign.py` runs the [replacement comparison](../study/redesign/README.md)
on the checked measurements. To verify them from source, run
`python checks/redesign_media.py` first. The second command retrieves nine
published redesigns and 33 original videos into `out/redesign-media`
and checks the feature counts and motion summaries. Allow about 2.7 GB
for these extra source files. No raw media enters Git or the portable
workbench. The manual workflow input is `redesign`. The viewer's
replacement table links to the corresponding original and follow-up takes.

## Cross-model sensitivity

```sh
python checks/spatial_replay.py
python checks/spatial_replay.py --refined --out out/spatial-half
python checks/learn_agreement.py
python checks/agreement_eval.py
python checks/step_sensitivity.py
python checks/opportunity.py
python checks/ledger.py
```

These offline checks use the recorded case banks and exact model responses. The first two reconstruct all five policies in a different, 3D engine on both time steps. The third refits only the two earlier simulation banks with whole operating cells removed. The fourth replays the new shorter landings. The fifth checks both fixed actions and adaptive replay on the finer 0.25 ms sample. The sixth computes a perfect-information limit after every decision is frozen. The last independently re-identifies chassis from rigid parts and joints, binds each attempt to its actual program call, checks all logical quotas, recomputes costs and checks the denominators.

Run `python checks/spatial.py --nominal` on Linux with the full physics installation to write the test scene and verify the powered and unpowered controls. Use `python checks/model_runtime.py --spatial`, `--refined`, `--short-deck` or `--fine` to regenerate that experiment with the pinned Ubuntu CPU runner. Each uses a separate ignored output tree. Within a new comparison only missing exact program replies are generated. The CLI does not write to the published ledger. Expect new calls and possible numerical differences across systems.

[CPU reproduction](../study/linux/README.md) · [Spatial comparison](../study/spatial/README.md) · [Reserved landing lengths](../study/agreement/README.md)

## Recompute with the original decision code

Run `python checks/history.py` from a full clone. The CI release job
also does this. A downloaded source ZIP or a shallow Git checkout can
run the ordinary recorded checks but cannot establish commit order.

The checker compares the split and protocol to the initial commit.
For each study it extracts the fixed version of the project that
preceded the result into a temporary directory. It checks when the
necessary observations and responses first entered the repository and
that their bytes are unchanged. It copies only the named JSON inputs
into that version. The older code recomputes the decisions, with the
comparison report withheld. A separate process compares the result
with the published one and rejects numerical differences after
rounding floating-point values to ten decimal places.

On the primary machine, all ten reports also matched exactly without
rounding. The [receipt](../study/chronology.json) lists the program
revision, first appearance of every supplied input, first appearance of
the report, and an output digest. Read `out/chronology.json` for the
same checks on the current machine.

| Comparison | Earlier code | Deposited result |
|---|---|---|
| Held-out gallery | `0acfca6` | `f2b9ef0` |
| Initial ramp on Mac | `b9f24f4` | `c7c6871` |
| Initial ramp on Linux | `b9f24f4` | `5d95c21` |
| First-take archive on both subsets | `98b060e` | `fa3b8cc` |
| Conditional retry on Linux | `f0a7168` | `5d95c21` |
| Conditional retry on Mac | `f0a7168` | `544a670` |
| Spatial rig | `8c49a96` | `7adda81` |
| Spatial rig at half step | `7adda81` | `75cba73` |
| New short landing interval | `848bb40` | `6e93c26` |
| Flat displacement and braking | `2c38637` | `39686b9` |

This checks version history and numerical replay. An earlier commit
cannot establish what people knew, identify every upstream calibration
take or prove that the coding model had no prior exposure. In particular,
the archive coding comparison was planned after the original trial
records were available. Its held-out status applies to fitting the
earlier prediction model. The follow-up is a retrospective comparison.
See [evidence boundaries](../study/EVIDENCE.md).

## Verification artifacts

[The manual Linux check](../.github/workflows/physics.yml) has no schedule. It uses a clean Ubuntu runner, read-only repository permissions and pinned checkout, Python and artifact actions. The release path tests the original smoke checks, the extension, a new three-run simulation, video replay, generated guides, the firmware header and headless browser behavior. The print path exercises a real CadQuery export separately. Committed JSON and the digest-bound design files remain usable after remote log retention expires.

To independently render the same 3D canvas geometry to image files with local Node 22 or later, use `node checks/render.cjs out/Ridge96/viewer.html out/projections`. The program tests the stage data in a disposable renderer. The HTML itself does not require Node.
