# Turning the evidence into a paper and poster

Use [report.md](report.md) as the main scientific narrative,
[bfcl_details.md](bfcl_details.md) for methods and secondary tables, and
[background.md](../../docs/background.md) for a presentation that assumes little
prior knowledge. This guide distinguishes writing-ready findings from work still
needed to assemble the actual ACL paper or printable poster.

## 1. Is the evidence sufficient?

**Yes, for a course paper with a bounded empirical claim.** We have complete
controlled and native studies, frozen methods, uncertainty estimates, full-response
examples and reproducibility artifacts. The paper can report a clear positive
controlled result together with a mixed and informative native result.

The current evidence is insufficient for a paper whose central claim is “NPF is a
universally superior tool-calling algorithm,” “CF reflects dependency role independently
of position,” or “our method improves stateful tool-chain execution.” Writing should
fit the evidence rather than require those stronger claims to be true.

| Component | Ready evidence | Assembly work still needed |
|---|---|---|
| Motivation and task definition | Plain-language guide, controlled/native distinction and real examples | Choose the final framing and project title |
| Methods | Frozen protocols plus detailed appendix | Condense into the ACL page limit; include the exact scoring routes |
| Results | Current CSV tables and complete paired primary tests | Build fresh native BFCL figures and final LaTeX tables |
| Discussion | Supported-claim/limitation map | Connect cautiously to prior decoding/tool-use literature |
| Reproducibility | Freeze/input/code hashes and validated report generator | Decide what code/data artifacts to release and how to cite them |
| Poster | Suggested panels, captions, speaker scripts and current handoff | Supply dimensions/template, author/affiliation details, approved logos and a QR target |

No new GPU generation is required merely to write the bounded findings. A full
related-work/novelty review, final ACL source and poster layout are still separate
editorial/design tasks. This reporting bundle is not itself a finished submission.

## 2. A defensible central message

Suggested paper message:

> Generation order matters for structured outputs, but the useful order depends
> on the task, model and representation. A dependency-sensitive benefit in a
> controlled lookup task does not transfer into a universal whole-response policy.

Possible titles:

- **Generation Order Matters: From Controlled Dependencies to Native Tool Calls**
- **When Should a Diffusion Language Model Commit an Answer?**
- **Dependency Order and Serialization in Diffusion Language Models**

NPF can be described as our **tested predicted-prefix heuristic**. The main
contribution is the controlled-to-native empirical investigation and its audited
negative/mixed findings. A novelty claim for prefix-based scheduling needs a proper
literature search; the completed experiment does not establish novelty by itself.

## 3. Draft abstract

The following is a provisional abstract to edit after selecting the paper's scope:

> Masked diffusion language models can commit answer tokens in different orders,
> raising the question of when useful intermediate information should become
> visible. We study this question through controlled lookup tasks and original
> function-calling requests. In a simulator-backed controlled study on 400 new
> states, prerequisite-first decoding improves dependent-argument accuracy more
> on two-hop tasks than matched one-hop controls: the interactions are 4.31 and
> 6.00 percentage points for LLaDA and Dream, with adjusted confidence intervals
> above zero. We then evaluate complete Python and JSON responses on 200 reserved
> BFCL questions. Python confidence-first decoding outperforms left-to-right by
> 22.5 points for LLaDA but underperforms it by 29.0 points for Dream. A predicted
> name-prefix-first heuristic improves against some baselines without establishing
> a consistent advantage over both. Error, EOS and parser analyses show that native
> accuracy also reflects serialization and evaluation choices. These findings
> support dependency-sensitive order effects in controlled settings while limiting
> claims of a universal schedule for native tool calling.

Do not rewrite “no consistent advantage established” as “equivalent to the best
baseline.” The latter requires a different hypothesis and evidence. If earlier
Exp 4/Stage 3 results are a central part of the final paper, add one concise sentence
and retain their documented validity/calibration caveats.

## 4. Suggested ACL paper structure

| Section | What to explain | Evidence to use |
|---|---|---|
| Introduction | Freedom to choose answer order; controlled dependence versus native serialization | One small task diagram and the two research questions |
| Related work | Masked diffusion decoding, structured generation, tool-call evaluation | Verified citations in `references.bib` as starting points; extend with a targeted novelty review |
| Experimental setup | Models/revisions, immutable one-token commitments, CF/PF/DF/L2R/NPF, units and splits | Report §2–3 and BFCL appendix §2–6 |
| Controlled results | Primary interaction and underlying arm accuracies; explain matched controls | `controlled_primary.csv`, `controlled_accuracy.csv`, layout appendix |
| Native BFCL results | Python primary family, both JSON routes, category mixture, Qwen qualification | `native_primary.csv`, `native_accuracy.csv`, `native_by_category.csv` |
| Analysis | Paired error transitions, NPF spill/fallback, EOS/length, illustrative failures | Expanded examples and descriptive CSVs |
| Limitations/conclusion | Scope, unresolved mechanisms, source grouping, annotation defect, non-equivalence | Supported-claim table and a short future-work paragraph |
| Appendix | Exact prompts, scoring, every primary comparison/CI, category tables and provenance | Detailed BFCL appendix and machine-readable artifacts |

Keep the principal results in the main paper. Do not hide the two inconclusive NPF
comparisons, the Dream CF reversal, or the fact that JSON has two scoring routes in
an appendix footnote. The earlier RQ1 role/position investigation is supporting
evidence with limitations, not a proof that CF learns a clean dependency order.

### A compact methods paragraph to adapt

> We evaluate frozen LLaDA-8B-Instruct and Dream-v0-Instruct-7B checkpoints in bf16,
> committing one token per full forward pass without remasking or a KV cache. The
> controlled study pairs two-hop and one-hop snapshots over 400 source states,
> counterbalancing input/output layouts and testing PF, DF and CF. Native evaluation
> uses 200 source-grouped original BFCL questions (50 simple_python, 50 live_simple,
> 100 live_multiple), reserved before development. Models generate whole Python
> CF/L2R/NPF and JSON CF/L2R responses using a shared 384-pass canvas and final EOS
> cropping. Python uses the pinned official parser/AST checker; JSON retains both
> a strict-reader/official-AST route and the unmodified official pipeline. The six
> primary Python comparisons use exact paired tests with Bonferroni correction
> and category-stratified source-bootstrap intervals.

This paragraph supplements, rather than replaces, the exact NPF boundary definition,
reference-model qualification and scientific freeze identifiers.

## 5. The small set of numbers to keep visible

| Model | Interaction (pp) | 95% CI | Adjusted 97.5% CI |
| --- | --- | --- | --- |
| llada | +4.31 | [3.00, 5.69] | [2.81, 5.94] |
| dream | +6.00 | [4.56, 7.56] | [4.38, 7.75] |

The adjusted intervals above are **97.5%** for two primary controlled contrasts.

| Model | CF | L2R | NPF |
| --- | --- | --- | --- |
| llada | 77.5% | 55.0% | 74.0% |
| dream | 37.0% | 66.0% | 65.0% |

Python Qwen AR reference: **80.5%**, descriptive and different-compute.
The native main contains 200 independent source groups and 2,400 completions;
controlled main contains 400 source states and 19,200 completions. Repeated
completions must not be presented as independent sample sizes.

| Model | First − second | Difference (pp) | Wins/losses | 95% CI | Adjusted CI | Adjusted exact p |
| --- | --- | --- | --- | --- | --- | --- |
| llada | CF-L2R | +22.5 | 57/12 | [15.0, 30.0] | [12.5, 32.5] | 2.25e-07 |
| llada | NPF-CF | -3.5 | 12/19 | [-9.0, 2.0] | [-11.0, 4.0] | 1 |
| llada | NPF-L2R | +19.0 | 44/6 | [12.5, 25.5] | [10.5, 28.0] | 1.95e-07 |
| dream | CF-L2R | -29.0 | 14/72 | [-37.0, -21.0] | [-40.0, -18.0] | 8.67e-10 |
| dream | NPF-CF | +28.0 | 67/11 | [20.5, 35.5] | [17.5, 38.5] | 3.67e-10 |
| dream | NPF-L2R | -1.0 | 9/11 | [-5.5, 3.5] | [-7.0, 5.0] | 1 |

The native adjusted intervals have **99.1667%** coverage and the primary rejection
rule uses the adjusted exact p-value. Use all six comparisons together. On a poster,
the effect estimate and adjusted CI may be easier to read than every decimal of a
p-value, but the family/decision rule should remain in a caption or methods box.

## 6. A poster that can be understood without prior context

The poster should communicate one chain of ideas. Do not copy the full appendix
onto it. Put the detailed report and data behind the eventual QR/link.

### Suggested reading order

1. **Question:** “Does the order in which an AI fills an answer change correctness?”
2. **Intuition:** an old order identifies a stock; that stock identifies its current price.
3. **Controlled test:** compare prerequisite-first with dependent-first, and subtract
   the same difference on a one-hop control.
4. **Realistic test:** now ask the model to write the whole original function call.
5. **Takeaway:** order matters, but the best whole-call policy depends on the model
   and output representation.

Suggested headline:

> **A useful answer order in a controlled task is not a universal tool-calling rule.**

Suggested short task explanation:

> Some language models can fill blanks in any order. We test whether they should
> first write information needed by another part of the answer. Then we test whether
> the same intuition helps when the whole function call must be generated.

### Figure A: task contrast

Show a compact two-hop `order → symbol → current quote` path beside its matched
one-hop joined row, with the same gold call and a visibly supplied scaffold.
Use a separate small native example where the entire call starts masked. This
prevents readers from assuming the controlled intervention supplies native gold
function names or argument boundaries.

Caption draft:

> **Controlled and native tasks test different questions.** Controlled snapshots
> pair a symbol→price dependency with a materialized one-hop control and supply
> call syntax. Original BFCL requests require generating the whole call, including
> function selection and syntax. Only the controlled task supplies dependency roles.

The existing `task_example.pdf` shows the **earlier synthetic** lookup design.
It is useful with that label, but does not depict the new trading scaffold or
whole-response native generation. The complete real trading example is in
[examples.md](examples.md), section 9.

### Figure B: dependency-sensitive controlled effect

Use two points/bars, one per model, for the main interaction in
`controlled_primary.csv`. Show adjusted 97.5% intervals and a zero reference.
Include the four underlying hop/PF/DF accuracies in a small adjacent table so readers
understand that the effect is largely DF errors under near-ceiling PF/control.

Caption draft:

> **Prerequisite-first has a two-hop-specific advantage in the controlled study.**
> Points show `(PF−DF)two-hop − (PF−DF)one-hop` on dependent-price correctness,
> averaging four layouts within each of 400 source states. Bars are 97.5% paired
> source-bootstrap intervals adjusted for two model-specific primary contrasts.
> The result concerns one fixed API scaffold, not full native function calling.

### Figure C: native whole-response order effects

Use `native_accuracy.csv` for Python CF/L2R/NPF and `native_primary.csv` for their
paired effects. Group by model and keep the same policy colors. If showing Qwen,
mark it as a fresh AR accuracy reference with different compute. Keep the two
inconclusive comparisons visible; do not put a significance star on a raw accuracy.

Caption draft:

> **The native Python CF/L2R ordering reverses across model checkpoints.** On the
> same 200 source-grouped questions, LLaDA scores 77.5/55.0/74.0% and Dream
> 37.0/66.0/65.0% under CF/L2R/NPF. Four of six preregistered paired contrasts reject
> after Bonferroni correction. NPF does not establish an improvement over both
> baselines. Accuracy uses the pinned official Python parser and AST checker.

### Figure D or compact analysis box

Choose either a same-question error example or the JSON route/representation
contrast. A repeated-call example is easy to understand without domain background:
the right function written twice can still be an incorrect full response. State that
the example was selected for illustration. The complete error table belongs in the
paper/linked appendix rather than a tiny poster legend.

If using errors, retain all 200 questions per arm as denominator. If using JSON,
show both scoring routes or explicitly label which route the graphic uses and
point to the other. Do not label a parse-validity column “valid Python syntax.”

## 7. Short explanations for a poster conversation

**What are we changing?** The order of immutable token commitments under a frozen
model. We are not training a new model or changing the answer key.

**What is a two-hop task?** Find the stock symbol from an order, then its current
price from another table. It is two linked lookups, not two tool executions.

**What is the control?** The same target answer is directly available in a joined
row. This helps distinguish a dependency-sensitive effect from a general preference
for generating one field first.

**Why can CF fail?** Its probabilities express the model's confidence, which may
favor a locally plausible but wrong token or an unhelpful serialization decision.
The current error associations do not identify a single universal cause.

**Is NPF our best method?** It is our tested predicted-prefix heuristic. It beats
some baselines, but its held-out advantage over the stronger baseline in each
model is not established. Presenting that result is scientifically useful.

**Did we evaluate tool execution?** The native subset checks generated call
structures/arguments. It does not provide an interactive tool-result chain. The
controlled simulator validates fixtures and targets, not autonomous model sessions.

**Why not claim the best BFCL score?** Our sample is 200 source-grouped questions
with a specified category mixture and output budget. It is not a full leaderboard
submission, and the AR reference differs in architecture and computation.

## 8. Figure and handoff provenance

Keep the compact academic style already agreed for paper graphics: DejaVu Serif,
restrained colors, clear axes, short legends, and readable text at the final ACL
placement. For the previously requested 0.85-textwidth figure, check fonts at that
actual width, with the requested 8pt minimum. A poster requires a separate check at
its physical display size; paper-sized8pt text is not a poster font recommendation.

The existing `pf_df_gap.pdf` concerns earlier Exp 4/Stage 3 tasks with differing table
sizes. It is not the fresh controlled-main interaction figure. Existing
`bfcl_errors`/`bfcl_commit_heatmap` charts are from the archived BFCL study and must
not illustrate the fresh native main. This report build preserves all figure bytes;
fresh BFCL graphics are still a subsequent assembly step.

The root `poster_materials.zip` was prepared before the fresh BFCL experiments and
contains old BFCL reports/figures. Use the newly generated
`paper_poster_materials.zip` in this bundle for the current evidence. It is a writing
handoff, not a standalone executable reproduction archive: model weights, all raw
generation traces and environment installations are not packaged.

## 9. Final information to supply for assembly

Before producing the final poster/PDF, decide the final title, author order and
affiliations, course naming, required poster dimensions/orientation/template,
approved logos/acknowledgments, and the actual contact/QR URL. None should be invented.
For the paper, choose the ACL page limit/submission variant and complete the related
work and bibliography. The repository contains evidence for writing; it does not
supply those author/design decisions automatically.

Use the full-precision CSVs and frozen source references, then audit the assembled
paper/poster against [validation.json](validation.json). The generated report is
validated as evidence; that does not certify the layout or scientific wording of a
future poster created from it.
