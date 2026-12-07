# Stage 1 development protocol: BFCL-derived matched dependencies

2026-11-29. This supersedes the broad single-turn priority in the initial survey for
Stage 1. It implements the subsequent discussion: first audit whether BFCL supports a
faithful matched prerequisite/dependent experiment, then validate development fixtures.
No historical model outputs/scores are inputs. This is not the final held-out preregistration.

## Audit before model outputs

Inspect the installed BFCL 2026.3.23 schemas, simulator constants, base-case initial
states, and reference call names. Report aggregate counts, defaults, repeated states,
and repeated answers. Do not count repeated benchmark cases as independent lookup facts.
Do not select cases or templates based on model accuracy.

The initial concrete schema family is:

`get_order_details(order_id).symbol → get_stock_info(symbol).price`

Both values are required arguments of the actual BFCL `place_order` API. Audit native
reference coverage separately from potential state-derived adaptations. If natural
cases lack diversity, report that limitation rather than calling constructed cases
native BFCL examples.

## Development adaptation

Use real schema names/types and the actual in-memory TradingBot implementation, with
**new seeded counterfactual states**. These are BFCL-schema/state-derived controlled
fixtures, not unmodified BFCL questions, sessions, or official leaderboard results.
The account is an isolated simulator fixture; no live trading service is contacted.

- Eight development sources: 4 sources each with 4 and 8 records, seed 1299011.
- Fresh random order IDs and prices. Symbols are drawn from BFCL's stock vocabulary.
  TSLA is excluded because it has 3 rather than 2 tokens in both local tokenizers.
- Fixed value formats chosen before the draw: symbol = 2 tokens, price = 6 tokens
  (three integer digits, decimal point, two decimal digits) in both local tokenizers.
  Field lengths are part of this scaffolded task, not inferred from a per-item gold answer.
- Two-hop: an order record gives its symbol and **historical** price; a separate
  quote record maps symbol to **current** price.
- Matched one-hop: a materialized order/quote join gives symbol and current price
  directly. The second table supplies irrelevant, real simulator volume values.
- Current price appears exactly once in each prompt; historical prices, volumes,
  and other prices are distinct. Both conditions have the same number of records
  and the exact same target call. Context token lengths may differ; report them.
- Counterbalance order-records/quotes-first input layout and symbol/price-first
  output layout. This is an H2 feasibility pilot, not an identifiable H1 role study:
  dependency role and argument identity/type remain linked.
- Output: `place_order(order_type="Buy", symbol="…", price=…, amount=1)`.
  Function name, constant arguments and punctuation are supplied. Both value fields
  are initially masked. This does not test free-form function selection or syntax generation.
- PF, DF, CF; greedy over the full vocabulary except the mask token; one token
  committed per full pass; no rewriting or KV cache; batch size 1. Eight passes per run.
- Full development grid: 64 items × 3 schedules = 192 decodes per model, 384 total.
  A source-limited smoke is labeled as such and cannot stand in for this full grid.

## Checks and scoring

1. Assert the same target symbol/current price across every source's two hops and layouts.
2. Verify the actual BFCL simulator chain and gold `place_order` execution on each
   generated state. Verify gold calls pass the official AST checker and wrong prices fail.
3. With each pinned real tokenizer, verify all gold fills preserve non-mask tokens,
   fixed field lengths, and the common 4096-token context limit.
4. Report symbol, numeric-price, full-call accuracy, observed commit order, timing,
   and parsing failures. No score threshold is changed after model inspection.
5. Every trace binds the fixture hashes, exact code hashes, settings, device, dtype,
   host, model snapshot and git state. A freeze file must exist before generation.

## Hardware and exit criteria

Preferred full pilot: one GPU type, bf16, one resident model per free GPU, using LLaDA
and Dream. The current coordinator has no CUDA device. If remote GPU authentication
is unavailable, finish simulator/tokenizer/CPU tests, save a resumable pilot command,
and explicitly mark the model-pilot/GPU calibration portion pending. Do not silently
switch the full experiment to CPU or infer model readiness from simulator checks.

A separately labeled, time-limited CPU smoke may validate model plumbing in float32;
it is not comparable to bf16 GPU results and cannot freeze the main-study GPU budget.

The final held-out study remains unfrozen. Before Stage 2, resolve the fixture/native
scope, establish adequate independent source diversity, finish the development model
pilot on the intended hardware, audit field/type and evidence-location confounds, and
write a separate main-study preregistration. No held-out generation is authorized here.
