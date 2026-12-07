"""Rebuild the current final-report evidence bundle from completed saved results.

    .venv/bin/python -m experiments.final_report

The historical plotting/diagnostic generator is preserved under
results/final_report/archive/pre_fresh_bfcl/generator.py. This entry point never
runs model generation, official scoring, primary bootstrap analysis, or figure generation.
"""
from experiments.final_report_bundle import h_copy, main, position_effect


if __name__ == '__main__':
    main()
