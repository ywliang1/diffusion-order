# Native BFCL development results — complete

**Updated 2026-11-30. All eight GPU workers and all 600 completions finished.**
Official scoring and the frozen provenance/trace checks completed successfully.
This is the **50-question native development pilot**, using BFCL's original requests
and function documentation. It is separate from the completed BFCL-derived synthetic
study. The **200 reserved native test questions have not been generated**.

## Completion and integrity

| Model | Complete workers | Questions | Completions |
|---|---:|---:|---:|
| LLaDA | 3 / 3 | 50 | 250 / 250 |
| Dream | 4 / 4 | 50 | 250 / 250 |
| Qwen2.5-7B AR reference | 1 / 1 | 50 | 100 / 100 |

These are the same 50 independent questions across models: 10 `simple_python`,
10 `live_simple`, and 30 `live_multiple`. Every expected run appears exactly once,
and the trace IDs match the score IDs. All 500 diffusion completions made 384 full
forward passes, filling the entire canvas before EOS cropping. All 600 outputs
contain EOS. The eight workers report complete; their actual hardware was NVIDIA
RTX A6000 on `rosetta21.csail.mit.edu`.

## Python accuracy — unchanged official parser and AST checker

| Model | CF | Left to right (L2R) | Name prefix first (NPF) |
|---|---:|---:|---:|
| LLaDA | 34 / 50 (68%) | 23 / 50 (46%) | 37 / 50 (74%) |
| Dream | 26 / 50 (52%) | 30 / 50 (60%) | 35 / 50 (70%) |
| Qwen AR reference | — | 38 / 50 (76%; AR) | — |

CF fills the most confident remaining position. L2R fills positions in order.
NPF predicts its own function-name prefix left to right through `(`, then switches
to CF. It uses no gold name or argument boundary. Qwen is a different model with
cached autoregressive decoding, so it is an accuracy reference rather than an
equal-compute comparison.

| Paired Python comparison | LLaDA wins / losses | LLaDA difference | Dream wins / losses | Dream difference |
|---|---:|---:|---:|---:|
| NPF vs CF | 7 / 4 | +6 pp | 11 / 2 | +18 pp |
| NPF vs L2R | 14 / 0 | +28 pp | 7 / 2 | +10 pp |
| CF vs L2R | 13 / 2 | +22 pp | 6 / 10 | −8 pp |

A win means the first policy is correct and the second is wrong on the same question;
losses reverse that. All remaining questions are ties in correctness. These are
**descriptive development results**, without confirmatory significance tests.
NPF is promising in both models. CF versus L2R has opposite signs across models.

## JSON accuracy — two explicitly distinct scoring pipelines

| Model | Policy | Strict complete JSON reader + official AST | Unmodified official JSON parser + AST |
|---|---|---:|---:|
| LLaDA | CF | 38 / 50 (76%) | 37 / 50 (74%) |
| LLaDA | L2R | 36 / 50 (72%) | 35 / 50 (70%) |
| Dream | CF | 33 / 50 (66%) | 33 / 50 (66%) |
| Dream | L2R | 35 / 50 (70%) | 35 / 50 (70%) |
| Qwen AR | AR | 37 / 50 (74%) | 37 / 50 (74%) |

The pinned BFCL JSON regex parser mishandles some valid nested arrays of dictionaries,
as established before model generation. The predeclared strict reader preserves
nested JSON and uses the unchanged official AST checker; it rejects malformed JSON,
duplicate keys, and surrounding prose, while accepting one complete fenced block.
The unmodified official-pipeline score is separately retained for every output.
These are different parser definitions, so their aggregate relationship need not
be monotonic. Python uses only the original official parser and AST checker.
NPF is defined only for Python in this protocol.

## Error and decoding diagnostics

Counts below use the original Python scoring pipeline; every row totals 50.
The checker's failure classification has precedence, so a parse or call-count error
can also obscure argument problems.

| Model | Policy | Correct | Parse error | Wrong function | Wrong call count | Argument error |
|---|---|---:|---:|---:|---:|---:|
| LLaDA | CF | 34 | 6 | 0 | 4 | 6 |
| LLaDA | L2R | 23 | 4 | 0 | 18 | 5 |
| LLaDA | NPF | 37 | 2 | 1 | 2 | 8 |
| Dream | CF | 26 | 7 | 2 | 2 | 13 |
| Dream | L2R | 30 | 7 | 1 | 2 | 10 |
| Dream | NPF | 35 | 8 | 1 | 1 | 5 |

NPF switched after a recognizable model-predicted name in **50/50 LLaDA** and
**45/50 Dream** outputs. Dream's other five runs fell back to full L2R, as specified,
and all five were incorrect. Every NPF prefix exactly matches its paired L2R token
prefix; all five full fallbacks exactly match their L2R outputs. Wrong predicted
names are retained and do not prevent a switch.

A committed token can contain both `(` and initial argument characters: this
argument spill occurred in 40/50 LLaDA transitions and 42/45 Dream transitions.
The intervention therefore fixes the function prefix plus any characters in that
same token; it does not isolate the function name at a character boundary. The
boundary and spill are recorded for every transition.

All outputs have EOS, but that alone does not establish adequate stopping behavior.
A post-hoc inspection flag (EOS position at least 368 on the 384-token canvas) marks
**17 LLaDA completions**, and no Dream or Qwen completions. Inspection found repeated
extra calls and some malformed responses. Several are complete, parseable multi-call
lists rejected for call count, rather than simply unfinished calls. These should not
all be labeled truncations, and a larger canvas is not guaranteed to fix them.
LLaDA L2R's 18 wrong-call-count failures account for much of its gap. No first-call
extraction, output repair, or question exclusion was applied.

Mean time per diffusion completion was approximately **103 seconds for LLaDA** and
**126–129 seconds for Dream**, with almost identical time across policies within a
model/format. Qwen averaged about 1–2 seconds per cached AR completion; its compute
profile differs. Exact per-arm timing and visible-length statistics are in
[the diagnostic artifact](dev_diagnostics.json).

## Benchmark annotation caveat

One original dev record, `live_simple_106-63-0`, has required array arguments
`auto_loan_payment_start` and `bank_hours_start` with empty sets of accepted values
in its original answer key. This was found before generation. It is retained in all
50-question denominators with its original label. Its inevitable official rejection
must not be attributed solely to model reasoning. No original question or answer
key was rewritten. See [quality notes](dev_quality_notes.json).

## What this supports and what comes next

These runs demonstrate that the native harness is operational and that decoding
order can change original BFCL development accuracy. Predicting the function prefix
first is a useful candidate for held-out evaluation. The results do **not** yet
establish a held-out gain, reproduce the synthetic prerequisite/dependent causal
intervention, or evaluate a dependent tool chain. Accuracy differences here can
involve formatting, repeated-call/stopping behavior, function selection, and
argument prediction.

Next, freeze a **separate native main protocol** on the 200 reserved questions:
fix the comparisons, scoring definitions, source-paired analysis, output budget,
and any length/EOS robustness checks before generating their outputs. Keep
full-response scoring and both JSON scoring pipelines; do not choose a parser or
repair rule from test performance. Native main generation remains disabled.
At the current design and 384-token budget, the core main study would contain
2,400 completions (2,000 diffusion plus 400 AR) and 768,000 full diffusion passes.
Multi-turn work requires a later stateful tool loop.

**Preparation update, 2026-11-30:** that separate native main protocol is now frozen
and ready. See [the main run instructions](../native_main_v1/status.md) and
[preregistration](../../../experiments/bfcl/final_stage/native_main/PREREG.md).
The 200-question main run has no model outputs yet; all results above remain
development-only.

## Artifacts and provenance

- [Actual original inputs and model outputs, including wins and regressions](dev_model_examples.md)
- [All 600 item scores](dev_scores.jsonl), [accuracy summary](dev_summary.json),
  [completion/diagnostic audit and input/output hashes](dev_diagnostics.json)
- [Original input/reference examples](dev_examples.md),
  [execution amendment](../../../experiments/bfcl/final_stage/native_v2/EXECUTION_AMENDMENT.md),
  [frozen method protocol](../../../experiments/bfcl/final_stage/native_v2/DEV_PROTOCOL.md)

Source base commit: `fee38d30cef8b3380afd3cfd826ed60450bb2dfa`.
The working tree contained uncommitted experiment code; the commit alone does not
identify this run. The immutable development freeze is
`e19a095d3c2e86df09a2417869311da23424969b4df8ba292de5be48c070657c`.
Scores SHA256: `830041e6aa669f571792d15813f08b7dfd3d4122416821f865e69505d1ac1b52`.
