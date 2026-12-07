# Development calibration v1

This amendment follows the Stage 1 ceiling result (384/384 correct at 4/8 rows).
It changes development fixtures only. The completed pilot's code, freeze, data and
traces remain unchanged. No held-out generation or final-study freeze is authorized.

## Fixed design before generation

- Sizes: 16, 32, 64 records per table; eight independent fresh states per size.
  Seed 1299029. No case or symbol is chosen using model outputs.
- Expand the symbol vocabulary to 256 invented four-letter uppercase strings that
  occupy two tokens in both pinned tokenizers. Select the first 256 qualifying
  candidates from 8192 unique seeded draws. These are simulator-valid identifiers,
  not the native benchmark's stock vocabulary. Check real simulator execution.
- Prices and historical prices retain the previous three-integer/two-decimal format
  (six tokens); sample all prices/history/volume distractors without replacement
  within each source. Fresh five-digit order IDs. Unique target calls across sources.
- Reuse the exact earlier prompt/scaffold construction, API schema, matched joined
  one-hop control, and PF/DF/CF implementation. Two symbol slots and six price slots;
  both fields initially masked, full vocabulary except mask, immutable commits,
  eight full forward passes, batch one, greedy, no KV cache, bf16 on GPU.
- At each size, stratify target order-row positions across eight evenly spaced
  positions including endpoints. Independently permute the same position set for
  target quote rows. Randomize other rows. Reverse input-table order and swap
  output-field order as in the first pilot.
- 24 sources × 2 hops × 2 input layouts × 2 output layouts = 192 conditions;
  576 decodes/model, 1152 total. Both models use the same fixture grid.
- Preserve the 4096-token common limit; stop if any condition fails alignment or
  exceeds it. Do not truncate records or silently drop long cases.

## Validation and provenance

Before model generation: actual BFCL simulator chain and order execution, official
AST acceptance of gold and rejection of wrong-price calls for all 24 sources, and
real-tokenizer alignment for all 192 conditions/model. Freeze code, protocol,
launcher, model revisions, data hashes and validation artifacts. Resume requires the
same settings and complete, unique known run IDs bound to this freeze.

Save strict symbol/price/full-call scores, parse failures, full commit traces,
runtime, source/condition IDs and hardware metadata. Report results by size, hop,
schedule and layout, with source as the independent unit. Run the official checker
on generated calls after completion; checker exceptions must stop that analysis.

## Difficulty rule and interpretation

For each size, average full-call accuracy across PF/DF/CF and the input/output
layouts, separately for each model and hop. A diagnostic candidate size requires:
one-hop accuracy at least 80% in both models; two-hop accuracy at least 20% in both;
and two-hop accuracy at most 95% in at least one. Prefer the smallest candidate size.
This is a development heuristic, not a hypothesis test or automatic main-study freeze.
It never conditions on the direction or significance of PF − DF or any schedule gap.
If no size qualifies, report that outcome and propose a new explicit amendment.

Known limits remain: one API family; supplied call scaffold; symbol/price types and
dependency roles linked; unequal context length across hops; invented identifiers.
Expanding vocabulary changes difficulty along with row count relative to the first
pilot, so do not attribute a cross-pilot difference solely to table length. Within
this calibration all sizes share the same symbol pool. Native BFCL generalization
and held-out statistical testing are later stages.
