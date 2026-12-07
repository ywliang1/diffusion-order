# Current final-report bundle

Start with [background.md](../../docs/background.md) for a plain-language introduction,
then [report.md](report.md) for the scientific narrative. This bundle contains the
evidence and writing material for a bounded course paper; final related-work review,
ACL assembly, fresh BFCL graphics and poster layout remain separate work.
No new experiments are required to reproduce this bundle.

- [bfcl_details.md](bfcl_details.md): complete BFCL methods, sampling/grouping, all
  categories, paired contingency tables, both JSON routes, errors, NPF/EOS and runtime.
- [paper_poster_guide.md](paper_poster_guide.md): claim boundaries, draft abstract,
  methods paragraph, paper structure, poster panels, captions and presentation explanations.
- [examples.md](examples.md): eight native cases and one matched controlled case,
  with literal inputs, full function documentation, original accepted answers and outputs.
- [bfcl_examples.json](bfcl_examples.json): machine-readable native example packets.
- [references.bib](references.bib): verified BFCL paper and pinned checkpoint references.
- [tables/](tables/): CSV exports for the controlled main, native Python/JSON accuracy,
  all six native primary comparisons, categories, parser disagreements, paired outcomes,
  errors, runtime/length, NPF/EOS diagnostics, layouts and earlier synthetic H2 results.
  CSV accuracy/effect fields state their units in names.
- [diagnostics.json](diagnostics.json): structured source-backed results, recomputed
  earlier synthetic diagnostics, new descriptive error summaries and input/code hashes.
- [validation.json](validation.json): score/table/link/provenance checks and output hashes.
- [archive/pre_fresh_bfcl/](archive/pre_fresh_bfcl/README.md): exact copies of the previous
  report, diagnostics, figure-validation record and generator. Archived BFCL results
  do not enter the new BFCL evidence.

`paper_poster_materials.zip` is the refreshed writing handoff. Its internal manifest
records every included file hash and identifies the older synthetic figures. It
excludes archived BFCL plots/results and all model weights/raw generation traces.
The root `poster_materials.zip` predates the fresh BFCL studies; use the new archive.

Rebuild from the repository root:

```bash
.venv/bin/python -m experiments.final_report
```

The command requires the completed fresh controlled and native analyses. It does not
generate calls, run official scoring, recompute primary bootstraps, modify scientific
freezes or regenerate any figure. It verifies all raw hashes recorded by the fresh
analyses, rechecks native arm/test identities, and recomputes only labeled secondary
diagnostics from existing traces/scores. Missing or inconsistent inputs fail the build.

`task_example.pdf` and `pf_df_gap.pdf` under `results/figures/` describe the earlier
synthetic tasks. Existing `bfcl_errors`/`bfcl_commit_heatmap` figures are from the
archived BFCL study and should not illustrate fresh native-main results.

Test the reporting helpers:

```bash
.venv/bin/python -m pytest tests/test_final_report_bundle.py -q
```
