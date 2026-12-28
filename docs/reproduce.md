# Reproduction from a clean checkout

## Runtime

Use the private repository's current main branch with a GitHub account that can read it. Commands assume a POSIX shell in the checkout. Use fresh output directories. No secret, provider account or bench is needed for recorded replays.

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

## Build and print

```sh
python -m forge build --out out/Ridge96 --zip out/Ridge96.zip
python -m forge build --variant ridge112 --out out/Ridge112
python -m forge build --variant star8 --out out/Star8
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

Run `RB_SUITE=rope python checks/physics.py` for the old-rule discrepancy and `RB_SUITE=shortlist` or `RB_SUITE=diversity` for their respective candidate sets. No registered hardware is contacted. `python tests/selftest.py --quick` is the authors' larger ten-course test. Reproducing their complete leaderboard with four paid frontier agents is outside the local experiments.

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

## Simulation and local model

```sh
python checks/virtual.py out/virtual
python -m forge.active
python checks/coder_replay.py
python checks/results.py
```

The first two commands regenerate the six-program and active trials from the native C++ solver. Platform floating-point differences can change threshold decisions, especially marginal stalls. Keep the observed result and investigate any drift. The last two commands reconstruct the recorded coding sessions without a model and independently recount experiment and chassis costs. Raw per-program results remain in [study/coder](../study/coder). The measured launch times in the model cache belong to the original runtime.

A fresh coding run requires an operator-supplied local Qwen3 0.6B GGUF with SHA-256 `7f4030143c1c477224c5434f8272c662a8b042079a0a584f0a27a1684fe2e1fa`. The original experiment used the locally installed Ollama qwen3:0.6b weights through [llama.cpp b13741](https://github.com/ggml-org/llama.cpp/releases/tag/b13741), with no server or network inference. Neither weights nor binaries are redistributed. Set `RB_GGUF` and `LLAMA_COMPLETION` to absolute file paths. Use a new, empty directory for an actual new run. An interrupted run can resume with the same directory. Only completed calls with matching prompt, model, grammar, seed and arguments are reused.

```sh
python -m forge.coder --live --out out/new-coder
python -m forge.coder --out out/new-coder
```

The first command generates virtual trials and local completions. The second replays them. New inference can differ with hardware and runtime, while stored responses make the ledger replay exact. The CPU runtime uses two threads. One timed-out local invocation during the conditional follow-up produced no complete program. Its process deadline was extended from 240 to 1200 seconds, leaving the token, model, seed, grammar and resource protocol unchanged. A timeout is not a successful trial.

## Verification artifacts

[The manual Linux check](../.github/workflows/physics.yml) has no schedule. It uses a clean Ubuntu runner, read-only repository permissions and pinned checkout, Python and artifact actions. The release path tests the original smoke checks, the extension, a new three-run simulation, video replay, generated guides, the firmware header and headless browser behavior. The print path exercises a real CadQuery export separately. Committed JSON and the digest-bound design files remain usable after remote log retention expires.

To independently render the same 3D canvas geometry to image files with local Node 22 or later, use `node checks/render.cjs out/Ridge96/viewer.html out/projections`. The program tests the stage data in a disposable renderer. The HTML itself does not require Node.
