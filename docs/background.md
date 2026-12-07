# Our project, explained from the beginning

This guide is for someone who has not studied diffusion models, tool calling, or
our experiments. Examples marked **toy example** explain an idea; they are not
claimed as measured model outputs. Examples marked **saved example** use values or
responses already present in this repository.

For the technical evidence, use the [final report](../results/final_report/report.md),
[detailed BFCL appendix](../results/final_report/bfcl_details.md), and
[complete input/output examples](../results/final_report/examples.md).

## 1. The project in one minute

We ask a simple question:

> If an AI can fill different parts of an answer in any order, does the order it
> chooses affect whether the answer is correct?

Some answers have parts that belong together. If a question asks for a company's
stock symbol and its current price, identifying the right stock helps identify the
right price. We test whether writing that useful intermediate answer first helps.

We begin with small lookup problems whose correct answers we can control. We then
test more realistic requests from a function-calling benchmark: instead of filling
two blanks, the model must write a complete software function call.

Our main finding is qualified: **putting a useful prerequisite first helps in the
controlled tasks, but the best order for complete function calls depends on the
model and output format.** There is no single winning order across everything.

## 2. What kind of AI models are we studying?

A language model receives text and produces text. That output can be an ordinary
sentence, a JSON object, or a piece of code describing a software operation.

Many familiar models write from left to right. To write “the answer is green,” they
produce the beginning before the ending. This is called **autoregressive**, or AR,
generation. Think of typing into a document with the cursor always at the end.

The two main models in this project—**LLaDA-8B-Instruct** and
**Dream-v0-Instruct-7B**—can instead fill a text canvas containing blanks, called
**masks**. They can consider a blank near the beginning or near the end next.
They are called masked diffusion language models. Think of filling a crossword:
you can start with whichever answer seems easiest, even if it appears later on
the page.

That analogy explains the freedom to choose an order. It does not mean the model
literally solves a crossword or uses the same algorithm as an image generator.
Our experiments use a specific, simple decoding procedure: **fill one token at a
time and keep it fixed**. Other diffusion decoding procedures can revise tokens;
we do not test all of those procedures here.

We also generate a reference result with **Qwen2.5-7B-Instruct**, an autoregressive
model. We use existing pretrained checkpoints. **We do not train or fine-tune these
models in this project.**

### What is a token?

A token is one piece of text in the model's vocabulary. It can be a whole word,
part of a word, a number piece, or punctuation. A token is not necessarily one
character. The models can split the same text into different pieces.

For readability, many examples below show a whole answer value as one blank. The
real decoder fills token positions. In the newer controlled BFCL task, we selected
value formats that use exactly two symbol tokens and six price tokens under both
models, so there are eight answer-token positions to fill.

## 3. Input, expected answer, and actual output

These three things should always be kept separate:

| Term | Everyday meaning | Example |
|---|---|---|
| Input or prompt | The instructions and information we give the model | “Find record17 and return its code and color,” plus two tables |
| Gold answer | The answer our data/checker says should be accepted | `{"a":"Orion","b":"green"}` |
| Model output | What the model actually writes | It might write the correct answer, a wrong value, or broken syntax |

The gold answer is used to **evaluate** the completed output. It is not secretly
provided as a hint during the main generation comparisons. Some earlier diagnostic
branches deliberately supply a correct or incorrect value; those are explicitly
labeled interventions rather than normal complete-answer generation.

**JSON** is a common format for organizing information as named fields and values.
In `{"a":"Orion","b":"green"}`, `a` and `b` are field names; `Orion` and `green`
are their values. Braces, quotes and commas mark the structure. We use this format
because it makes different parts of an answer easy to identify and check.

### What is a table in our experiments?

A table is information written as text in the prompt. The model does not get an
Excel file or a database connection. It sees rows containing keys and values.
Different experiments serialize those rows differently, including explicit field
labels and JSON-like records.

The words in the early tasks are often arbitrary labels. If one table links
`Orion` to `green`, the model should follow that supplied link. It should not need
outside knowledge about astronomy or colors.

## 4. A two-hop lookup, using a tiny example

**Toy example:**

First table:

| Record | Code |
|---|---|
| record17 | Orion |
| record42 | Cedar |

Second table:

| Code | Color |
|---|---|
| Orion | green |
| Cedar | blue |

Question: “For record17, return the code as `a` and the color as `b`.”

The correct path is:

```text
record17 → Orion → green
             a        b
```

The expected answer is:

```json
{"a":"Orion","b":"green"}
```

This is **two-hop** because the color requires two linked lookups: find the code
in the first table, then use that code in the second table.

We call `a` the **prerequisite** and `b` the **dependent** answer. Here that means
the lookup path for `b` passes through the value returned as `a`.

The model can still read both tables and infer `green` before writing `Orion`.
Two-hop does not make writing `b` first logically impossible. Our question is
whether the *generation order* changes how reliably the model gets it right.

## 5. What is the matched one-hop control?

We need a comparison where both answers are equally correct but there is no need
to follow the intermediate link to find `b`.

**Toy one-hop version of the same problem:**

| Record | Code | Color |
|---|---|---|
| record17 | Orion | green |
| record42 | Cedar | blue |

Now both answers are directly available in the row for record17. The final gold
answer remains exactly the same.

The second table in the real controlled experiment is still present, with filler
information. We also control record counts and vary table/output order. A control
should avoid introducing unnecessary differences, although the one-hop join does
change the information arrangement and cannot remove every difference between tasks.

Why include it? Suppose “fill `a` first” helps on **both** task versions. That
could reflect a general preference for that field, its location, or its value type.
If the benefit is larger on two-hop tasks, that is more consistent with the
dependency being relevant.

“Matched” means the versions are connected by design. It does not mean we have
proved that they are identical in every respect.

## 6. The order on the page is different from the order of generation

Both procedures below can end with the same displayed JSON:

```json
{"a":"Orion","b":"green"}
```

But the blanks can be filled in different orders:

| Procedure | First commitment | Second commitment |
|---|---|---|
| Prerequisite first | Fill `a` with `Orion` | Fill `b` with `green` |
| Dependent first | Fill `b` with `green` | Fill `a` with `Orion` |

So “first” can mean three different things:

- **Input position:** which evidence row/table appears first in the prompt.
- **Output position:** which answer field appears first in the final JSON/call.
- **Commit order:** which blank the model fills first while generating.

We vary these separately where the task design allows. In some early studies the
prerequisite is field `a`; in others roles are reversed. Therefore “A-first” is not
always the same as “prerequisite-first.”

## 7. The generation methods in everyday terms

| Name | What it does | Important qualification |
|---|---|---|
| L2R: left to right | Fill the leftmost remaining blank | A schedule for the diffusion model; not a new AR model |
| R2L: right to left | Fill the rightmost remaining blank | An earlier comparison method |
| Random | Choose a remaining blank using a fixed random seed | A reference order, not random word sampling |
| CF: confidence first | Fill the blank whose best guess has the highest predicted probability | Confidence can be high even when the guess is wrong |
| A-first / B-first | Finish one named answer field before the other | Field identity is different from dependency role |
| PF: prerequisite first | Finish the known prerequisite field, then its dependent field | Uses roles known from our constructed task |
| DF: dependent first | Finish the dependent field before the prerequisite | A deliberate comparison to PF |
| NPF: predicted name-prefix first | Start a function-call prefix left to right, then switch to CF | Uses a model-predicted prefix, not the correct function name |

Within a prioritized field, PF/DF use confidence to decide which of that field's
remaining tokens to fill next. They need not spell a multi-token value strictly
left to right.

### What does “commit” mean?

In these experiments, committing a token is like writing an answer in ink: later
steps can see it, but cannot erase it. This matters because an early wrong answer
can steer later predictions.

### How does confidence first work?

At each step the model predicts a probability distribution for every remaining
blank. We take the most likely token at each blank, then compare those best-token
probabilities. CF chooses the blank with the largest one.

**Toy example:** one blank's best guess is `Orion` with probability 0.90 and another
blank's best guess is `green` with probability 0.60. CF fills the `Orion` blank first.
After that commitment, it runs the model again: the remaining probabilities can change.

These are the model's probabilities, not a guarantee that its answer is 90% correct
in the real world. We measure correctness separately.

### Why swap roles and move fields around?

Suppose CF writes `a` first. Perhaps it understands that `a` contains a useful
prerequisite. But perhaps it just favors the first field or a familiar field name.

We can keep the meanings unchanged while reversing the final layout:

```text
{"a":"Orion","b":"green"}  versus  {"b":"green","a":"Orion"}
```

We can also change the instructions so `b` holds the code and `a` holds the color:

```text
{"a":"green","b":"Orion"}
```

Now the prerequisite is `b`. Comparing these versions helps ask whether the model
follows the dependency, a field name, or a position. That is the idea behind **RQ1**,
our study of observed confidence-first commitment order.

The three-field follow-up adds an independent answer `h`, such as a shape read
directly from the target row. It gives another reference point for the order
comparison. However, evidence location and role labels were still not fully
separated in the actual design. We therefore describe the observed patterns without
claiming that they prove a general rule about the model's internal reasoning.

## 8. Why the early tasks supply an answer scaffold

The early tasks provide a partly written answer:

```text
{"a":"<MASK>","b":"<MASK>"}
```

The braces, field names and quotation marks are already supplied. This is a
**scaffold**: it lets us study the order of answer values without also requiring the
model to invent all the formatting.

An incorrect completion might be:

```json
{"a":"Orion","b":"blue"}
```

The format is fine, but `b` points to the wrong row. Another output could have the
right values but broken syntax. Different metrics let us distinguish those cases.

The experiments with two- and three-token values ask whether results survive when
an answer takes several pieces to write. They do not mean two- or three-hop tasks.
**Value length and lookup depth are different variables.**

### Another early experiment: supply one answer value ourselves

We also tested what happens when the first field is held fixed while the model
predicts only the other field. Using our toy tables, the branches would be:

| Branch | State of `a` while predicting `b` | What the comparison asks |
|---|---|---|
| Masked | `a` remains blank | Can the model find `b` without a visible intermediate answer? |
| Gold | We supply the correct value `Orion` | Does a correct visible clue help? |
| Predicted | We supply the model's own initial guess | Does its actual guess help or propagate a mistake? |
| Wrong | We deliberately supply another row's code, `Cedar` | Does the prediction move toward that wrong code's color, `blue`? |

This is an intervention on the model's visible context, like giving it a correct or
misleading clue. It differs from PF, which makes the model generate the prerequisite
itself. The original pilot found that wrong prefills could steer dependent answers,
but those early tasks also had formatting problems. They are supporting diagnostic
evidence, not a replacement for the newer controlled main study.

## 9. How the newer controlled BFCL task works

BFCL—the **Berkeley Function Calling Leaderboard**—is a benchmark about making
software function calls. Before testing its original requests, we built a
controlled task around a BFCL trading function.

**Saved example, with only the relevant rows shown:**

Historical-order snapshot:

```json
{"order_id":42681,"symbol":"LGZX","historical_price":764.34}
```

Current-quote snapshot:

```json
{"symbol":"LGZX","price":995.39}
```

The instruction is to buy one share of the **same stock as historical order 42681**,
using its **current** price. The correct path is:

```text
order 42681 → stock LGZX → current price 995.39
```

The target call is:

```text
place_order(order_type="Buy", symbol="LGZX", price=995.39, amount=1)
```

The model fills the symbol and price inside this supplied call. The old price 764.34
is a distractor: it is a genuine value in the prompt but not the requested value.
The real experiment includes 32 records per table, rather than just these two
relevant rows. Its matched one-hop version puts the symbol and current price in
the row for the requested order, plus a filler table.

This example comes from source `main 1-test-n32-s0000`. The complete prompt and
saved outputs are available in the [literal examples](../results/final_report/examples.md).
The stock symbol and prices are invented experiment fixtures.

The trading simulator checks that the constructed states and target calls make
sense. The language model itself reads text snapshots; it is not repeatedly
calling the simulator, observing results, or trading in a real account.

## 10. What is a software function call?

A function is a named operation with inputs, called **arguments**. For example:

```text
set_volume(volume=70)
```

means “call the operation named `set_volume`, passing 70 as the `volume` argument.”
It is a structured way for a language model to tell software what to do.

An **API** is a defined interface through which software requests operations or
information. A function call is one way to express such a request.

A function description tells the model which operations exist, what their
arguments mean, which are required, and what types they accept. The model may have
to choose among several operations before filling in the arguments.

Producing a function-call string is different from executing it. Our native BFCL
study grades the produced call structure and arguments with the benchmark checker;
it does not operate a real device or contact an external service.

## 11. How original native BFCL tasks differ from our controlled task

In the native study, we use original benchmark requests and function descriptions.
We do not fabricate the user's question or add matched one-/two-hop versions.

**Saved example:**

```text
User: Set the volume to 70
Available function: set_volume(volume: integer)
```

Here the model must write the **entire response**, including the function name,
argument name, number, brackets and punctuation. There is no supplied call scaffold.

Dream's saved left-to-right output is:

```text
[set_volume(volume=70)]
```

Its saved confidence-first output on the same question is:

```text
[set_volume({"volume": 70})
```

The first passes the checker. The second fails and is classified as an argument
error by the pinned official parser/checker, although the text also has visible
structural problems. The label does not mean its Python syntax was independently
certified as correct. This is one illustration, not a statement that one policy
always behaves that way.

The checker can accept several documented answers or optional-argument choices.
It is not simply comparing spaces, quotation marks, or an exact reference string.
But its parser and rules are still part of the measurement, which is why we keep
their versions and limitations explicit.

The official **AST checker** compares a structured representation of the call:
which function was selected and which arguments were supplied. AST stands for
abstract syntax tree. We rely on the benchmark's rules and also document the
parser behavior; accepting a decoded structure is not an independent guarantee
that the raw text is perfect Python.

Another **saved LLaDA example** asks “what version?” and supplies several candidate
functions. CF writes:

```text
[version_api.VersionApi.get_version()]
```

L2R writes:

```text
[version_api.VersionApi.get_version(), version_api.VersionApi.get_version()]
```

The second response calls the right operation twice and fails the expected call
count. “The model knew the function” is therefore not enough for the whole answer
to count as correct.

Both examples, their original IDs, and the full candidate function documentation
are in [examples.md](../results/final_report/examples.md).

## 12. What is NPF, and why try it?

When writing a function call, fixing its beginning may give the rest of the answer
a useful structure. NPF is a simple heuristic for testing that idea without
supplying the correct function name.

For an illustrative response:

```text
[set_volume(volume=70)]
```

NPF starts left to right until the model's own text looks like a function name
followed by `(`. Then it lets confidence first choose the remaining positions.

Two details matter:

- If the model predicts the wrong name, NPF still switches. It does not consult the
  answer key or verify the name before continuing.
- A single token can contain `(` plus some argument characters. Therefore the
  initial phase can fix a little more than just the function name. If no recognizable
  prefix appears, the decoder stays left to right for the whole response.

PF and NPF should not be confused. PF knows which answer field is a prerequisite
in a task we constructed. NPF recognizes a prefix the model generated itself on
an original benchmark question. They test different ideas.

## 13. Why generate 384 tokens if a call can be short?

We give each native diffusion policy the same 384-slot output canvas and 384 model
passes, filling one slot per pass. Afterwards, we keep the text before the first
end-of-response marker in final output order. That marker is called **EOS**.

CF could fill an EOS near the end before filling earlier words. Stopping the moment
EOS is committed would leave those earlier positions unfinished. Completing the
canvas first avoids that particular mismatch between generation order and final
text order.

This protocol also has limits. A response can contain an EOS and still have repeated
calls or mistakes. We have not shown that 384 is the best possible budget or that a
different stopping rule would leave every comparison unchanged.

Qwen uses its normal cached left-to-right generation and can stop naturally. Its
accuracy is useful context, but comparing it with our diffusion models does not
hold architecture, training and computation equal.

## 14. What experiments have we run?

The project developed in stages. A pilot is a small initial check; development data
helps choose a setup. A held-out main study is the separately reserved evidence
used to evaluate the resulting questions and hypotheses.

| Study | Plain-language question | What it contributed |
|---|---|---|
| Copy and lookup pilots | Can the models fill the blanks, and do visible values steer later answers? | Showed useful effects but also task-format problems |
| Format/difficulty checks | Are mistakes caused by confusing tables or by the intended lookup? | Tested clearer formats and documented unsuccessful validity checks |
| RQ1 | When CF chooses freely, does it finish dependencies or output positions first? | Described order patterns, with important role/position confounds |
| Exp 4 | Does forcing the prerequisite first help more on two-hop than one-hop tasks? | Strong synthetic order effects, with documented format/calibration caveats |
| Stage 3 | Does the effect persist when values take 2 or 3 tokens? | Mostly supporting results, plus one inconclusive Dream interaction |
| Three-field follow-up | Does adding a third answer help separate role from position? | Additional evidence, but the confounds were not fully resolved |
| Fresh controlled BFCL study | Does the dependency-sensitive effect appear in simulator-backed API argument completion? | Completed 400 new states with matched controls |
| Native BFCL development | Can we generate and score entire original function-call responses reliably? | Completed 50 original development questions and 600 responses |
| Native BFCL main | Which full-response policies work on reserved original questions? | Completed 200 held-out questions and 2,400 responses |

An earlier BFCL run used another setup and is now historical. It is not pooled with
the fresh BFCL evidence. In particular, old BFCL charts and the old poster handoff
should not be mistaken for the newest native results.

For a detailed tour of the earlier experiments, see
[experiment_walkthrough.md](experiment_walkthrough.md). It was written before the
fresh BFCL studies, so use the current final report for the latest BFCL conclusions.

## 15. What did we find?

### Controlled tasks: the prerequisite helps

In the fresh controlled main study, both models saw the same 400 new states.
The main comparison asks whether PF's advantage over DF is **larger on two-hop
tasks than on the one-hop control**.

That additional benefit is about **4.31 percentage points for LLaDA** and
**6.00 points for Dream**, with both adjusted uncertainty intervals above zero.

A percentage point is an absolute difference between percentages. Going from 90%
to 96% is a gain of 6 percentage points. It is not the same as a 6% relative increase.

Many wrong dependent prices match the distracting historical price. This is
consistent with copying a nearby plausible value, but we would need another
experiment that changes only the distractor to establish that explanation more firmly.

### Native BFCL: the best order depends on the model

On the 200-question held-out Python study:

| Model | Confidence first | Left to right | Predicted prefix first |
|---|---:|---:|---:|
| LLaDA | 77.5% | 55.0% | 74.0% |
| Dream | 37.0% | 66.0% | 65.0% |

LLaDA does much better with CF than with L2R. Dream shows the opposite pattern.
NPF helps compared with some baselines, but we have not established that it reliably
beats the stronger baseline in each model. The fresh Qwen AR reference is 80.5%
in Python, with the different-computation qualification explained above.

Changing the required response to JSON also changes the scores substantially. We
report two JSON scoring routes because a known parser limitation affects the
interpretation. The lesson is that full-call accuracy combines understanding the
request, selecting an operation, choosing values, producing syntax, and stopping.
It is not a pure measurement of one abstract reasoning skill.

## 16. How do we decide whether a result is convincing?

We run several methods on the **same underlying problem**, so comparisons are paired.
The important question is how often methodA succeeds whereB fails, versus the reverse.

For example, LLaDA CF beats L2R on 57 native questions and loses on 12. The net gain
is 45 out of 200 questions, or 22.5 percentage points. Counting wins and losses makes
the comparison more informative than looking at unrelated success percentages.

We also report **confidence intervals**: uncertainty ranges for the estimated
effect under the stated sampling procedure. These do not guarantee that every
future task will fall within the range. We account for multiple main comparisons
so that testing several hypotheses does not silently make a chance success easier
to advertise. The detailed report specifies the statistical procedures.

Repeated versions of one problem are not independent new problems. The controlled
study has 19,200 completions but 400 independent source states. Native main has 2,400
completions but 200 original question groups. We keep these denominators explicit.

An inconclusive result does not show that two methods are equivalent. It means the
specified analysis did not resolve that comparison at its chosen threshold.

We also **freeze** a study before its main run: write down the questions, settings,
comparisons and scoring rules, then record file fingerprints called hashes. That
makes it easier to detect an accidental change or avoid quietly choosing a more
favorable analysis after seeing the answers. A crash can resume the same plan;
recovery should preserve completed predictions rather than replace inconvenient
ones. These records support reproducibility, but do not remove every limitation
of the task design or benchmark.

## 17. A simple way to explain the whole project aloud

**About 30 seconds:**

> We study AI models that can fill different parts of an answer in any order.
> On controlled lookup tasks, writing a useful intermediate answer first improves
> the accuracy of the answer that depends on it. But when the model must write a
> complete software function call, there is no universal best order: confidence
> first works better for one model, while left to right works better for another.
> The way an answer is represented and checked also matters.

**About 90 seconds:**

> Imagine finding an old order, identifying its stock, and looking up that stock's
> current price. We ask whether an AI should write the stock symbol before the
> price. To make the comparison fairer, we also create a version where both values
> are directly available in one row. On 400 new states, both models show a larger
> prerequisite-first benefit on the dependent version.
>
> We then use 200 original function-calling questions. Now the model must generate
> everything, including which function to call and all the punctuation. Here the
> results are more complicated: LLaDA benefits from confidence-first generation,
> while Dream benefits from left-to-right generation. Starting with a predicted
> function prefix helps in some comparisons but is not a consistent improvement
> over the stronger baseline. So controlling answer order matters, but a rule that
> works on a simple dependency does not automatically solve full tool-call generation.

These scripts summarize completed findings. They should not be presented as a
claim that our models execute real trading actions or solve multi-step tool chains.

## 18. Common questions

**Does two-hop mean two function calls?** No. In our controlled study it means two
linked lookups in the prompt. The output is still one `place_order` call.

**Is L2R the same model as the Qwen reference?** No. L2R is a generation order we
apply to LLaDA or Dream. Qwen is a separately pretrained autoregressive model.

**Does PF receive the correct prerequisite value?** No in the main complete-answer
comparisons: it receives the known field role, then predicts the value itself.
The earlier “gold prefill” diagnostic is a different experiment.

**Does NPF know the correct function name?** No. It uses the model's own prefix,
including wrong names, and retains failed transitions as L2R fallbacks.

**Can a correct answer appear late on the page but be generated first?** Yes. That
is exactly why output position and commitment order are different.

**Are confidence scores explanations of the model's reasoning?** No. They help
choose the next token position and describe behavior, but do not directly reveal
the model's internal reasoning process.

**Why is this a natural language processing (NLP) project?** The inputs are language instructions and textual
evidence, and the output is structured language/code. We study how language models
connect instructions to evidence and serialize their answers under different
generation procedures.

**Are the newest BFCL scores official leaderboard scores?** No. They use a pinned
benchmark snapshot and a specific source-grouped subset. The Python checker is
official; JSON has two explicitly documented parser routes. The sample and
aggregation differ from a full leaderboard submission.

**Do we need more experiments before presenting?** We have enough completed evidence
for the bounded findings above. Claims about a universal best order, stateful tool
chains, or the exact cause of the observed errors would require additional studies.

## 19. Where to go next

- [Current final report](../results/final_report/report.md): the scientific narrative.
- [BFCL details](../results/final_report/bfcl_details.md): full methods, statistics and diagnostics.
- [Literal examples](../results/final_report/examples.md): actual inputs, answer sets and whole outputs.
- [Paper/poster guide](../results/final_report/paper_poster_guide.md): a writing plan and presentation wording.
- [Earlier illustrated walkthrough](experiment_walkthrough.md): the older experiment history, with its original caveats.
- `dlm/`: shared model loading, masked canvas, commitment schedules, decoding and scoring utilities.
- `experiments/bfcl/final_stage/`: the fresh controlled and native BFCL protocols/runners.
- `results/bfcl_final/`: their frozen data, saved predictions, scores and analysis artifacts.

The example values above come from saved controlled source `main 1-test-n32-s0000`
and native questions `live_simple_244-126-2` / `live_multiple_249-113-0`.
The miniature record/code/color tables are explicitly invented teaching examples.
Current numerical claims are cross-referenced to the generated final-report bundle;
if new experiments are added, update this introduction together with that bundle.
