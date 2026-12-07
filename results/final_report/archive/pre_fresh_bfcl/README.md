# Historical pre-fresh-BFCL report bundle

The four files listed in [MANIFEST.json](MANIFEST.json) are byte-exact copies of the
old `results/final_report/{report.md,diagnostics.json,validation.json}` and
`experiments/final_report.py`. The manifest records original paths and SHA256 hashes.
They preserve prior diagnostics and figure styling/provenance; they are not current
BFCL findings. Archived report links/commands refer to their original locations and
software, not this directory's current location.

The old generator is preserved as source history, not a current entry point. Use
`python -m experiments.final_report` from the repository environment to rebuild the
new bundle. Rewriting this bundle does not modify the historical files.

The former archived BFCL argument-error rates use 400 outputs/order; the fresh native
main uses 200 original questions/arm and different prompts/budgets. Never pool those
samples or treat their scores as the same experiment.
