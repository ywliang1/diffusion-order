# Native BFCL held-out single-turn study, version 1

This protocol is fixed after native development and before any native main
prediction. The user requested this next stage on 2026-11-30. It evaluates the
original BFCL questions, separately from the completed BFCL-derived synthetic
study. Development was used to validate the harness and choose this design;
development scores are not pooled with held-out results.

## Sample fixed before development

Use exactly the 200 questions already reserved in native development execution v2:
50 `simple_python`, 50 `live_simple`, 100 `live_multiple`. Promote `test.jsonl`
byte-for-byte, preserving its IDs, source groups, raw native entries, candidate
functions and official Python/JSON prompts. Its SHA256 is
`9834791887842326e5fe71960d87f87f972a66504987812185b1525641e0ab3b`.
The parent development freeze is
`e19a095d3c2e86df09a2417869311da23424969b4df8ba292de5be48c070657c`.

The original seed (1299201), exclusion ledger and conservative connected source
groups remain fixed. Historical prepared IDs and their entire related groups
were excluded. There is one question per source group and no development/test
group overlap. The heuristic does not guarantee detection of every paraphrase
or exclude pretraining contamination. The 25%/25%/50% mixture is this study's
target, rather than the full BFCL leaderboard aggregate.

No main answer contents are read to choose questions, budget, prompts, decoding
boundaries or statistics. The evaluator opens them only after every main arm is
complete. Native source/answer files are hash-pinned, and generation packets do
not contain ground truth. No replacement, exclusion or early stopping based on
results is permitted. Annotation defects remain in the official denominator.

## Design and decoding

Retain the development design without algorithm changes:

- LLaDA-8B-Instruct, revision `08b83a6feb34df1a6011b80c3c00c7563e963b07`.
- Dream-v0-Instruct-7B, revision `05334cb9faaf763692dcf9d8737c642be2b2a6ae`.
- Fresh Qwen2.5-7B-Instruct AR reference, revision `a09a35458c702b33eeacc393d103063234e8bc28`.
- Diffusion: Python CF/L2R/NPF and JSON CF/L2R, greedy over the full vocabulary
  except mask; batch one, bf16, immutable commits, one token per full forward
  pass, no cache. Model-specific logits alignment and attention settings are
  unchanged. Token ties take the lowest vocabulary index; confidence-position
  ties use the same fixed question/format seed as development.
- Generate the entire response from masks. Supply no function name, punctuation,
  call scaffold, argument span, gold boundary or per-question output length.
- CF chooses the highest-confidence remaining position; L2R fills positions in
  order. NPF fills left to right through a recognizable model-predicted function
  name and `(`, then switches to CF. Wrong names still trigger; no recognizable
  prefix means full L2R fallback, retained in scoring. Commit whole tokens and
  log any argument-character spill in the boundary token. This is not a pure
  intervention on function-name characters alone.
- A common **384-token canvas** is retained for all diffusion arms. Every decode
  fills all 384 slots in 384 full passes; only then crop at the earliest EOS in
  final position order. Never stop when CF first commits an EOS. All missing-EOS,
  empty, malformed, repeated-call and incomplete outputs remain in scoring.
- AR uses the same original format-specific messages, greedy cached generation,
  natural EOS and a 384-new-token maximum. It is an accuracy reference with a
  different architecture and compute profile, rather than an equal-compute order
  comparison. No historical AR outputs are reused.

The canvas was chosen from development reference coverage; no test references
are rendered for calibration. All selected prompts were checked with 512 output
slots reserved under a 4096-token context limit, so 384 remains within that check.
Development showed repeated calls near the canvas boundary, especially for LLaDA
L2R; EOS presence does not resolve this. The main study measures native accuracy
under this fixed budget, not unrestricted generation. Do not infer pure semantic
reasoning from a policy gain. A length/EOS intervention, if later pursued, belongs
to a separately frozen secondary robustness stage; none is silently added here.

The fixed grid is **200 × (2 models × 5 arms + 1 AR model × 2 formats) = 2,400
completions**: 2,000 diffusion and 400 AR, with **768,000 full diffusion passes**.
There are no random-order arms, extra sampling seeds, schema reordering, output
repairs, or multi-turn episodes in this main study.

## Outcomes and scoring

Pin `bfcl-eval==2026.3.23` and the original source files recorded in development.
Python primary correctness uses the **unmodified official Python parser and AST
checker**, comparing the full generated message against the complete accepted
answer set. Do not reduce a response to its first call or compare only with one
rendered reference. Model parse failures are errors; unexpected checker exceptions
abort scoring as harness failures.

JSON reports two predeclared outcomes for every completion:

1. Complete strict JSON reader (or one whole fenced JSON block), then unchanged
   official AST checker. Reject duplicate keys, NaN and surrounding prose.
2. Unmodified official JSON parser plus the same AST checker.

The pinned official regex parser mishandles some valid nested arrays of dictionaries,
discovered before development generation. Neither route replaces the other.
Both parser tolerances and both scores must be disclosed in format comparisons.
Do not call the strict-reader result an identical official leaderboard score.
The adapter's 30 software fixtures passed before native development, and its code
is unchanged and pinned in this main freeze.

Report overall and per-category accuracy, parse validity and mutually exclusive
checker failure classes: parse error, wrong function, wrong call count, argument
error. Every error rate uses **all selected questions** in its arm as denominator,
not only successfully parsed or selected-function-correct cases. The checker's
failure precedence can obscure simultaneous mistakes. Retain native labels and
flag detected empty accepted-value sets; this narrow audit is not a guarantee of
otherwise perfect annotation.

Also report EOS absence, cropped token lengths/near-boundary count (EOS position
at least 368), NPF transitions/fallback/spill, and measured seconds. Near-boundary
is an inspection flag, not an established truncation diagnosis. All failures stay
in the complete-grid metrics.

## Primary family and paired inference

The six primary contrasts are **CF − L2R, NPF − CF, NPF − L2R**, independently
within LLaDA and Dream, on **Python official correctness**. Use two-sided inference;
either direction is possible. Do not choose the successful contrast after test.

For each contrast, report the difference in percentage points, paired wins/losses,
the two-sided exact McNemar/binomial p-value conditional on discordant questions,
and `min(1, 6 × p)` as the Bonferroni-adjusted p-value. The preregistered familywise
decision is adjusted p ≤ .05. This conditional test uses the usual exchangeable
paired-label null; it is separate from the bootstrap uncertainty estimate.

Use **100,000 paired source-cluster bootstrap replicates**, seed **830291**,
resampling whole source groups within the three category strata, holding counts
50/50/100 fixed. Each source currently contains one question; all of its policy/
format/model outcomes move together. Use the same resamples for all estimates.
Report percentile 95% CIs and, for all six primary contrasts, approximate
Bonferroni **99.1666667%** CIs (quantiles .05/12 and 1−.05/12). Bootstrap intervals
are approximate and can differ from exact-test decisions in a small discrete sample;
the adjusted exact test defines the primary rejection decision. Retain zero and
negative results. No equivalence or absence-of-effect claim follows from a CI
crossing zero or a non-rejection.

JSON CF−L2R under both routes, JSON−Python for CF/L2R under both routes, individual
arm intervals, category breakdowns, error diagnostics and the AR reference are
**secondary/descriptive**, with unadjusted 95% bootstrap intervals where computed.
No separate familywise discovery claims are made for these. A Python/JSON difference
includes representation/parser effects and is not automatically a reasoning effect.

The sample size stays at the 200 reserved sources. Development discordance suggests
roughly 6–8 pp ordinary 95% interval half-widths for the primary differences at this
size, before category-mixture changes; adjusted intervals will be wider. This is a
rough precision estimate, not a power guarantee or a promise to detect small effects.
Do not add data, stop early, retune settings or inspect interim accuracy to reach a
desired conclusion. Require all 2,400 unique expected runs before scoring/analysis.

## Execution, recovery and audit

Use isolated `native_main` code and `results/bfcl_final/native_main_v1/` outputs.
Never modify the frozen native development or controlled-study sources. Before
generation freeze this protocol, source/config/input/model revisions, software
validation and the parent development score checksum in `freeze.json`.

Eight fixed workers: **3 LLaDA** (67/67/66 questions, 335/335/330 completions),
**4 Dream** (50 questions and 250 completions each), **1 Qwen** (200 questions,
400 completions). Keep every question's policies/formats together within a model.
The category-rotating partition is unchanged. Queue workers onto any available GPU
subset; a worker loads its own full model. This is independent inference, not DDP.
Use the same GPU family where feasible and retain actual hardware/software metadata.
Observed development throughput suggests roughly 10 hours on eight A6000s; main
question lengths, I/O and model loading can change that estimate.

Record raw/cropped text, token IDs, all diffusion commitments/confidence, EOS/NPF
boundaries, timing, GPU and revision metadata. Lock each trace against simultaneous
writers, atomically save resume state, and refuse unknown/duplicate runs or changed
scientific identity. GPU indices are portable execution metadata; recovery preserves
saved outputs and records every attempt. An interrupted final record is an integrity
error requiring an explicitly recorded recovery, not permission to alter predictions.

Only after every arm is complete, run the pinned CPU evaluator, validate all source
and score identities, and compute the frozen analysis and report. No final test
results exist at the time of this protocol. This native subset assesses single-turn
function calling; `live_multiple` does not provide dependent tool-result chains.
Stateful multi-turn evaluation requires a later separate simulator/conversation loop.
