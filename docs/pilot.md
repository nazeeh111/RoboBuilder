# A matched trial on a future bench

**No powered test has been authorized or performed.** This is an offline
scheduler and evidence audit. It never opens a device, makes an inference
request or submits results to a service. The [field guide](field-guide.md)
covers individual measurements. Each kit's TEST.md defines its bench
checks. Only reviewed stock Ridge programs for Ramp 1 are eligible.

## Try the blank register

From the repository root use a new output folder. If needed, create the
starting package with `python -m forge build --out out/Ridge96`.

```sh
token=$(python -m forge.pilot register out/Ridge96 examples/pilot.json --out out/pilot)
echo "$token"
python -m forge.pilot audit out/pilot --fingerprint "$token" --out out/pilot/blank.json
```

Expect eight pending assignments, zero launches, a 0–100% possible
success rate in each arm and no comparison. The [example](../examples/pilot.json)
cannot accept outcomes. Its prices and times are placeholders.

## Register before seeing outcomes

For a future authorized study, create a new private config with
`example` set to false. Describe each actual setup, including the
board and surface identifiers, start fixture, nominal geometry, reset
procedure and power conditions. Group dependent setups under one
`family`. List earlier calibration families in `development_families`.
The tool rejects repeated setup IDs and family overlap. It cannot
recognize the same board under an alias. Define the number of independent
families, stopping rule, operating constraints and scoring plan in advance.

The four assignments per setup start with the same verified package,
inventory and generation seed. The software shuffles their order.
Use independent assembly IDs across assignments, reset the equipment
and retain interrupted and unstarted slots. Separate the coordinator's
`protocol.json` from the observer's `observer.json`. The latter contains
only opaque codes and two empty slots per code. Remove any policy clues
from observer materials while retaining the original recordings.

| Assignment | Information after a failed first attempt |
|---|---|
| `upstream` | The official simulation result and task failure |
| `direct` | Also the exact filmed failure and camera measurements |
| `guard_no_assay` | Conditional retry using `feedback --guard --no-reading` |
| `agreement` | Two-model retry using `feedback --agreement` with up to one paid diagnostic |

These are prospective common-start controls. Keep the same Qwen3 0.6B
checkpoint, llama.cpp build, code language and generation settings printed
in the protocol. One preselected program and official check consume the
first of four proposal slots. Each subsequent call consumes one slot,
including rejections. Allow one official check per proposal, at most two
physical attempts per assignment, and the same cash and person-minute
ceilings. A policy that does not use a reading cannot trade the allowance
for more attempts. Follow the original bench limits even if a proposal
passes in simulation. No obligation to continue an unsafe trial exists.

Save the emitted fingerprint in the separate experiment log **before
starting**. Retain the checkout revision, actor transcripts, judge files,
board measurements, unedited clips and timestamps. The token binds the
registration bytes and source versions. It cannot prove the date, hide
an assignment from someone holding the key or verify that an operator
followed the assigned policy.

## Enter returns

Use private folders outside version control. All file references below
are relative to the registration directory. Copy each verified package
without editing it. Use `python -m forge trial` and the human review
fields from the [field guide](field-guide.md). Keep the original files.

* Leave the value in `returns.json` as `null` for a pending slot. A
  deliberately stopped assignment receives a reviewed return, even if
  its `events` list is empty. Give the reason and costs incurred.
* On closure, enter the coordinator's return under that slot's code.
  Copy the model SHA and assigned seed from the registered plan. Record
  observed money spent in the registered currency, elapsed **person-minutes**
  and any extra `measurement`, either `"grip"`, `"motor_scale"` or `null`.
  Count requested diagnostics even when the reading was unusable.
* Store one `calls` entry after the common start per additional model
  request. Each has `prompt_tokens`, `generated_tokens`, and the proposed
  `design_sha256` or `null` for an invalid response. The maximum is 768
  tokens including up to 96 generated tokens. A second program must
  match a logged proposal.
* Each event names one verified `kit` directory and an actual `chassis`
  ID. Reuse the ID only for the same assembly within that assignment.
  An assembly that could not be completed uses `"kind": "assembly_failed"`.
  A launch without its recording uses `"kind": "lost"`. In either case
  set `clip`, `record` and `contained` to `null`. An assembly failure
  consumes material and an attempt slot. A lost recording also counts as
  a launch and leaves its outcome unknown.
* For `"kind": "trial"`, give the video and reviewed record paths.
  `contained` is true only for a verified crossing with five seconds of
  upright, intact containment. A failed crossing has false containment.
  Unknown crossing or unobservable containment uses `null`. Do not spend
  another slot after a success or an unresolved result.
* The observer independently enters an object at the matching event
  index in `observer.json` with `clip_sha256`, `crossing` and `contained`.
  Both grades are booleans or `null` for unknown. Leave unused, lost and
  assembly-only slots empty. Resolve any disagreement against source
  evidence before scoring. Never replace a missing recording with a
  later take or a generated video.

This illustrates the shape of a return with an unscored event. No data
are supplied by this example.

```json
{
  "reviewed": true,
  "model_sha256": "copy from protocol.actor",
  "seed": 0,
  "calls": [],
  "measurement": null,
  "cost": 0,
  "minutes": 0,
  "reason": "replace with observed stopping reason",
  "events": [{
    "kind": "trial",
    "kit": "kits/Ridge96",
    "chassis": "assembly01",
    "clip": "video/take01.mp4",
    "record": "records/take01.json",
    "contained": null
  }]
}
```

Run `audit` again with the saved fingerprint and a new output path. The
auditor verifies package, course, stock, source, assigned starting program,
clip and record identities. It rejects reused videos and trial IDs. Model
usage, authorization, independent observer identity, actual assembly,
money, time and adherence still need external review.

## Read the result

Task success requires crossing **and** containment. The report separates
crossings, launched attempts, scored false passes, failed assemblies and
unsuccessful physical chassis. A successful timing change on one assembly
means two tests and zero unsuccessful chassis. Charge money and time for
all interventions, failed work and resets. Rates per success are undefined
when there are no confirmed successes.

Pending assignments and unresolved outcomes widen the success bounds.
A missed cash or time ceiling is retained and flagged. The audit withholds
paired comparisons for unresolved data, budget violations or fewer than
two independent families. Otherwise, it reports agreement minus each
control per assigned task and descriptive 95% intervals resampling whole
families. Very few families cannot establish a reliable effect. Do not
combine a future pilot with the existing historical or simulated estimates.
