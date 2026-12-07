# Archived historical BFCL stage

These files are retained solely for provenance. They are **not** the active final-stage
experiment, and their results/conclusions must not be used in the fresh study.

The six implementation modules, six YAML configurations, and two protocol documents
retain their original bytes. [MANIFEST.json](MANIFEST.json) records their former paths,
SHA-256 checksums, and source-checkout commit. Root `lenient.py` is a compatibility import
for the pre-existing parser tests; the actual historical implementation is here.

**This is a source snapshot, not a relocated runnable package.** Some scripts compute
the repository root from their original file location, import old module names, and
write to the historical `results/bfcl` namespace. Do not execute them in place. For historical
reproduction, use a separate checkout of the recorded old commit or restore the snapshot
to its original layout in a separate workspace. The source commit predates the fresh study.

Historical results remain untouched in `results/bfcl/`. Nothing from that trace/score
directory should be loaded by the new final-stage analysis.
