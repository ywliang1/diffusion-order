# BFCL-derived matched dependency study: main v1

Prepared after the user's request for the full experiment and explicit selection of
**400 states**. This authorizes a new held-out study beyond the earlier development-only
protocols. Freeze this document, code, configuration and fixtures before model generation.
Do not inspect main predictions before that freeze, tune on them, or stop early based
on observed accuracy, effect direction or significance.

## Question and scope

Does committing the prerequisite symbol before the dependent price improve dependent
argument accuracy more on two-hop lookups than on matched one-hop controls? These are
BFCL-schema/simulator-state-derived controlled tasks using TradingBot `place_order`.
They are not native BFCL questions, autonomous tool-use sessions or leaderboard scores.
The supplied scaffold tests argument completion; function selection and free-form
syntax generation are outside scope. Symbol/price identity and type remain linked to
dependency role, so this study does not identify a general role-versus-position effect.

## Development decision and sample size

The frozen calibration rule selects the smallest qualifying table size using accuracy
averaged across schedules and layouts, independently of schedule ordering. Both 32 and
64 rows qualify; select **32 rows**. One-hop accuracy is 100% for both models; mean
two-hop accuracy at 32 rows is 92/96 for LLaDA and 91/96 for Dream. Larger observed gaps
at 64 rows are not a reason to override the rule.

Use **400 fresh states**, a new data seed/domain (1299061), and the same pinned
256-symbol vocabulary as calibration. These test unseen states/compositions, not new
symbol vocabulary. Exclude exact development-state or complete-gold-call duplicates
by assertions before generation. Do not filter on main model behavior. Vocabulary,
schema, prompt template and numerical formats are fixed from development.

The source-level primary-contrast SD in the eight 32-row development sources is about
0.231 for LLaDA and 0.281 for Dream. A rough normal approximation at 400 sources gives
95% CI half-widths of 2.3 and 2.8 percentage points. Eight development sources give an
uncertain variance estimate; this is not a power guarantee, especially for small effects.
All 400 sources will be analyzed, including failures. No optional stopping or extra
main samples after inspecting significance. A new study requires a separate protocol.

## Fixed design

- For each source: two-hop historical order ID → symbol → current quote; matched
  one-hop materialized order/current-quote join plus volume filler. Same gold call,
  same number of records; correct price appears exactly once in either prompt.
- Counterbalance input table order and output field order, giving four layouts per hop.
- Eight target-anchor-position strata, 50 independent states per stratum, covering
  the whole table including endpoints. Quote positions are permuted independently
  within each block of eight states. Other rows are randomly ordered.
- Both models, all sources, both hops, four layouts, PF/DF/CF: **3200 conditions ×
  three schedules = 9600 decodes/model; 19,200 total**. Four layouts are repeated
  measurements, not independent samples.
- Symbol = two tokens; price = six tokens (three integer digits, decimal point,
  two decimal digits with no trailing zero). No per-item oracle length selection.
- Frozen scaffold supplies `place_order`, `order_type="Buy"`, `amount=1`, punctuation
  and field names. Both value fields initially masked. Greedy full-vocabulary decoding
  except mask, immutable commits, one token/full pass, eight passes, batch one,
  no KV cache, bf16. Same pinned LLaDA/Dream revisions and attention behavior as development.
- Decode/tie seed 1299061. This is deterministic decoding; independent sources provide
  sampling variation. Additional decoding seeds are not planned.
- Common 4096-token limit. Require every condition to align with both real tokenizers.
  Stop on validation failure; never truncate, drop or substitute hard items silently.
- Prefer the same GPU type for both models. Save actual device, dtype, model revision,
  source/code/config hashes, git state, host, commit traces and timing. Hardware/runtime
  differences are descriptive; this is not a cross-model speed benchmark.
- The user subsequently made eight GPUs available before main generation. Use four
  independent source shards per model, one resident model per GPU. Assign source index
  `i` to shard `((i // 8) + anchor_stratum) % 4`: exactly 100 states and 2400 decodes
  per worker, with 12/13 states from each anchor stratum. This deterministic assignment
  uses no outcomes. Keep all hops/layouts/schedules of a source in its worker, retain
  the same decoding seed, and require all four shards/model before inference. The
  default launcher assumes eight visible GPUs on one host; individual workers can run
  on separate hosts. Sharding changes execution only, not the design or estimands.

## Outcomes and scoring

Primary outcome: strict numeric **dependent-price correctness**, as fixed in development.
Secondary: exact symbol, both fields, complete call, parsing failures, and field-level
accuracy by input/output layout. Compare generated calls using the official BFCL AST
checker and the actual frozen `place_order` schema. No output repairs or permissive
rescoring. Malformed calls count as full-call failures; a correctly generated price
can still count as correct for the primary field outcome. Checker exceptions stop
official scoring and must be resolved/reported, not counted as model errors or excluded.
Any disagreement between official full-call scoring and the runner must stop analysis.

Mechanism descriptions: among wrong-price two-hop DF outputs, report the share equal
to the target historical order price, with denominator and non-numeric failures;
also report symbol/price error overlap and observed CF commitment behavior. These are
secondary descriptions, not independent confirmatory tests.

## Paired inference

For each source, model, hop and schedule, average the four layout correctness values.
Define `gap(hop) = accuracy(PF, hop) - accuracy(DF, hop)`.
The **primary contrast for each model** is:

`interaction = gap(two-hop) - gap(one-hop)`.

Positive values support a larger prerequisite-first benefit in the dependent task
within this fixed template. Report the underlying arm accuracies and both hop gaps,
so an interaction is not interpreted without its components.

Use 10,000 **paired source-cluster bootstrap** replicates, seed 1299077. Resample
sources with replacement within the eight anchor-position strata, retaining each
sampled source's complete layout/hop/schedule/model vector. Never resample individual
conditions as independent observations. Preserve each stratum's sample count and
weight sources equally. Use the same resamples for every contrast and both models.

Report percentile 95% CIs for estimates. For the two primary model-specific contrasts,
also report **97.5% CIs** (Bonferroni adjustment for the family of two). A positive
adjusted interval is the prespecified criterion for model-specific support. Bootstrap
intervals are approximate, especially near ceiling. Report zero-width intervals as
such, without treating perfect observed accuracy as population certainty. No p-values
or equivalence claim are planned. An interval crossing zero is inconclusive.
Run official scoring and analysis in the installed BFCL 2026.3.23 environment
(NumPy 1.26.4); save analysis package versions with the output.

All other comparisons (CF versus PF/DF, full-call interaction, layout/position effects,
cross-model differences, error patterns) are secondary/descriptive, with unadjusted
95% CIs where provided. Label them accordingly; do not replace the primary contrast
with a favorable subgroup, omit a layout or choose a different table size post hoc.

## Completion and later work

Require every unique expected run ID, both models, matching frozen metadata and
all 19,200 decodes before main inference. Crashes may resume identical settings;
record failures and retain completed outputs. Do not run concurrent writers for the
same trace/model. Freeze changes require a versioned amendment and a new untouched
test set if outcomes have been inspected.

Native BFCL generalization and any autoregressive reference are separate later
experiments. These controlled results alone do not establish performance on native BFCL.
