# Native BFCL main study: proposal, not yet enabled

The 200 native test IDs/source groups are reserved before dev generation. Their
answers do not set the response budget or decoding boundaries. No test outputs may
be generated until a separate main protocol, settings and code/data hashes are frozen.

Before that freeze:

1. Complete and score all 600 native dev generations, including the fresh AR reference.
2. Check whole-response decoding, equal diffusion forward budgets, model-specific EOS,
   NPF's predicted-prefix boundary/spill/fallback, malformed calls and output-length
   coverage. Preserve failures; any method revision stays on dev with a versioned record.
3. Retain and disclose native answer-key defects and the pinned nested-JSON parser
   issue. Python has the unchanged official parser/AST score; JSON has both strict-reader
   semantic and unmodified official-pipeline scores. Do not silently switch metrics.
4. Measure GPU time and choose the final common canvas from dev only. No test-based
   length tuning, supplied gold names/spans, answer-dependent masks or synthetic rewriting.
5. Freeze primary contrasts and multiplicity. Candidate comparisons are CF versus
   L2R, and Python NPF versus each of those baselines, within each diffusion model.
   Python official accuracy is the direct native benchmark outcome; the JSON format
   comparison must disclose its two scoring routes. Keep parse, call-count, function
   and argument errors over all selected questions, and category-level results.
6. Use paired question/source inference, stratified by the fixed category mixture.
   Repeated policies/formats are not independent samples. Treat AR as a fresh accuracy
   reference with a different architecture and compute profile, not a commitment-order
   intervention on the same model. Specify intervals, family adjustment, missing-run
   rules and fixed sample size before test generation.

If the dev definition is retained, the proposed main grid is:

- 200 actual native questions: 50 simple Python, 50 live simple, 100 live multiple.
- Two diffusion models × (Python CF/L2R/NPF + JSON CF/L2R): **2000 diffusion decodes**.
- One newly generated AR reference × two formats: **400 AR generations**.
- **2400 completions total**, all newly generated. At 384 slots, diffusion alone costs
  768,000 full forward passes. Use measured dev throughput to budget this stage.

This is a native single-turn subset, not a full BFCL leaderboard submission and not
the synthetic one-/two-hop intervention. To study actual dependent tool chains later,
build the official `multi_turn_base` simulator/conversation loop with source-family
splitting and separately frozen response/episode budgets. `live_multiple` tests
function selection; it does not supply a dependent chain of tool results.
