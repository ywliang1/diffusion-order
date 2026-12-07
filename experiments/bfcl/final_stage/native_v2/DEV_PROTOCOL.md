# Native BFCL single-turn development protocol: execution revision 2

The user requested **original BFCL questions**, correctly structured decoding, and
single-turn evaluation before any multi-turn extension. This experiment uses the
pinned `bfcl-eval==2026.3.23` native question/answer files. It is separate from the
completed BFCL-derived synthetic study. No old predictions or scores enter this work.

## Tasks and inputs

- Categories: `simple_python`, `live_simple`, `live_multiple`.
- One supplied function tests argument filling; several candidate functions test
  function selection plus arguments. These are single-turn tasks, not artificial
  one-/two-hop tasks or dependent tool chains. Preserve category labels and tool count.
- Preserve original user requests, native function names, values, argument order,
  requiredness and candidate functions. Keep the original native entry and its hash.
  Add only BFCL's official language hints and classic system formatter. Function docs
  are JSON in both conditions; vary only the official Python/JSON return-format instruction.
  Preserve any original system message using the official concatenation convention.
- Generate the **entire assistant response**. No supplied call scaffold, punctuation,
  function name, arguments, gold token spans or per-item gold output length.

## Freshness, grouping and split

Exclude historical prepared IDs and every connected source group containing one.
Do not read historical outputs. Components join category-local live function-document
IDs, exact toolsets, normalized identical requests and request templates with numeric/
quoted values removed. This is conservative heuristic grouping, not a guarantee that
all paraphrases are detected. Grouping never changes the actual question text.

Before selection, require every Python/JSON prompt to fit all three tokenizers under
4096 tokens with a reserved 512-token output budget. Do not truncate function lists
or questions; report context exclusions. Choose one random original question per
selected source group, reserving all of its other variants from the other split.

- Dev: 10 simple Python, 10 live simple, 30 live multiple = **50 questions**.
- Test IDs reserved: 50/50/100 = **200 questions**, disjoint source groups from dev.
- Seed: 1299201. The split precedes dev predictions. Test answer contents are not used
  for output-budget calibration. All questions are actual BFCL entries.
- These category/source weights define our native subset, not the full leaderboard
  aggregate. Exclusion concerns project exposure, not model pretraining contamination.

## Whole-canvas diffusion policies

Use the same fully masked response canvas and full-forward budget for every diffusion
policy. Greedy over the vocabulary except mask; token ties take the first vocabulary
index, confidence-position ties use a fixed per-question/format RNG. Immutable commits,
one token per full forward pass, batch one, no KV cache, bf16, frozen models. Dream's
shifted logits and math-attention setting remain as implemented in the shared loader.

1. **L2R:** commit output positions 0, 1, 2, …, L−1.
2. **CF:** at each pass, commit the remaining position with highest top-token probability.
3. **NPF (Python only):** commit left-to-right until the **jointly decoded model-generated
   prefix** contains a syntactically recognizable qualified function name followed by
   `(`, then switch to CF on every remaining position. A leading list bracket and a
   Python code fence are recognized. Never inspect gold names, answer keys, or gold
   spans. A wrong predicted name still triggers the switch and is scored normally.
   A token can include `(` and initial argument characters: commit it whole and log
   the spill. Never split a token or pretend the boundary aligns perfectly. If no
   recognizable prefix is produced, continue L2R for the whole canvas; retain the failure.

The sequence is **masks → policy-driven commitments → all L slots complete → EOS cut
→ scoring**. Do not terminate when CF first commits an EOS at an arbitrary position.
After all L passes, cut at the earliest EOS by final output position. Empty, malformed,
missing-EOS and truncated responses remain in scoring. Record raw IDs/text, cropped
text, every chosen position/token/confidence, EOS commitment and NPF transition.
Audit literal control-token IDs against model EOS and chat-template boundaries;
some tokenizer files do not mark their chat-turn/mask tokens as special. Do not
infer the stop set solely from tokenizer special-token metadata.

NPF is a gold-free function-prefix policy, not the synthetic PF/DF intervention and
not a claim that schema order reveals a dependency graph. JSON has CF/L2R only;
JSON key order does not define an equivalent name-prefix boundary.

## Output length and reference baseline

Validate one rendered dev reference per question in both formats against the complete
native answer set. Correctly materialize nested alternatives for dictionaries and lists
of dictionaries; do not treat answer-key alternative lists as actual argument values.
Use all dev reference renderings for length coverage, with the annotation caveat below.
Choose one common length across models/formats: round up `(longest reference + one
EOS + 32-token margin)` to a multiple of 64, capped by the reserved 512 slots. Save the
actual choice/maxima in `dev_config.json`. Stop for a prospective amendment if it does
not fit. One canonical reference plus margin is not a guarantee that all generated or
acceptable test responses fit; assess EOS/truncation on dev before the main freeze.

Fresh **Qwen2.5-7B-Instruct** reference: original prompts, both formats, greedy cached
autoregressive generation, maximum new tokens L and natural EOS stopping. This is an
accuracy reference with a different compute profile, not an equal-compute causal baseline.
Pin all three local model revisions. Do not use any historical AR outputs.

Full dev grid: 50 × 2 diffusion models × (Python CF/L2R/NPF + JSON CF/L2R) = **500
diffusion decodes**, plus 50 × 2 formats × one AR reference = **100 AR generations**.
Main generation is disabled pending dev inspection and a separate frozen main protocol.

## Scoring and native benchmark issues caught before generation

Python uses the unmodified official parser and AST checker. Every prediction is checked
against the full ground truth, not just the rendered reference. Known parser failures
are model serialization errors; unexpected checker exceptions propagate as harness
failures. Distinguish wrong function, call count and argument errors. No historical
lenient repairs, gold-based function substitution, or success-only denominators.

The pinned official **JSON regex parser truncates valid nested arrays of dictionaries**.
The original dev entry `live_multiple_64-26-0` exposed this with a native food-order
request. For JSON, use a strict complete-message JSON reader (or exactly one full fenced
block), reject duplicate keys/non-JSON numeric constants, then pass the decoded calls
to the unchanged official AST checker. This is a prospectively disclosed scoring adapter,
not the identical official JSON parser pipeline. Save **both** the structural-reader
score and the unmodified official-pipeline score, including disagreements. Do not
present the corrected JSON score as an unmodified official leaderboard score or hide
the differing parser tolerances in a Python/JSON comparison. Software fixtures reproduce
the issue before any model generation; the Python official pipeline is unaffected.

The native dev entry `live_simple_106-63-0` has required array arguments with **empty
sets of accepted answers** (`[]` rather than `[[]]`); no value can satisfy that key in
the pinned official checker. Retain the original question and answer key. Flag this
annotation defect in dev QA, keep it in the complete official-score denominator, and
avoid attributing its inevitable rejection solely to a model. An intended empty-array
rendering is used only for length coverage, never to replace the official ground truth.
Do not discard questions to make reference validation pass. Store all QA results.

Dev results are descriptive and may guide a separately versioned main design. They
are not held-out evidence. Do not launch test predictions until that protocol is frozen.

## Execution and provenance

Freeze code, prompts, native source/answer files, split, model revisions, budget,
scorer tests and this protocol before dev predictions. Three LLaDA shards, four Dream shards, one AR shard; keep all a question's
formats/policies together. Rotate the round-robin offset across category boundaries
so shard totals differ by at most one question. Queue these eight fixed jobs onto
any available GPU subset. Hardware assignment is
execution metadata, not part of the scientific resume contract, so a failed shard
can move GPUs while retaining its predictions and logging each attempt. Preserve
actual device, host, dtype and software versions. Reject simultaneous writers.

After all dev arms complete, use the pinned BFCL environment to verify native data/
scorer provenance, score every expected run, and inspect accuracy, format failures,
EOS/truncation, NPF boundaries/spill/fallback, runtime and input/output examples. Then
freeze the native main study on the already reserved test IDs. Multi-turn stateful
evaluation remains a later separate stage.

Execution-only change: see [EXECUTION_AMENDMENT.md](EXECUTION_AMENDMENT.md). The original native_v1 code/data/freeze are preserved; no native predictions existed before repartitioning.
