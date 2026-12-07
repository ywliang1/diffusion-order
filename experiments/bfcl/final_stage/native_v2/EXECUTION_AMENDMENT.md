# Execution amendment: eight workers before native generation

The user made eight GPUs available and requested eight workers for efficiency.
No native v1 predictions or state files existed when this revision was prepared.
Preserve the original v1 code, data and freeze rather than editing its frozen files.

Change only execution partitioning and output/module namespace:

- V1: 3 LLaDA + 3 Dream + 1 Qwen = 7 workers.
- V2: **3 LLaDA + 4 Dream + 1 Qwen = 8 workers**.
- Rotate round-robin category offsets to balance total question counts while retaining
  every format/policy of a question together. LLaDA gets 17/17/16 questions and
  85/85/80 completions. Dream gets 13/13/12/12 questions and 65/65/60/60 completions.
  Qwen gets all 50 questions and 100 completions. The total remains **600**.
- Allocate the extra worker to Dream based on earlier runtime evidence, not native
  accuracy. Native throughput remains unmeasured; a speedup is not guaranteed. Inference
  work is reduced per Dream worker, with one additional model load across the study.
- Use the identical original 50 dev questions, 200 reserved test IDs, source groups,
  prompts, full answer sets, model revisions, 384-token canvas, per-item seeds,
  CF/L2R/NPF algorithms, EOS rules, parser adapters and scoring definitions.
- Output is isolated in `results/bfcl_final/native_v2/`. Never pool v1/v2 outputs or
  start both versions. V1 remains available for provenance and reproduction.

Freeze v2 before any native generation. The freeze records the parent v1 freeze hash,
identical parent artifact hashes and the absence of prior native generations. This
amendment changes no hypothesis, sample, decoding method, score or stopping rule.
Held-out native main generation remains disabled pending development assessment.
