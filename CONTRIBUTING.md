# Contributing

## Current milestone flow

- `main` is the published stable line.
- `v0.3` is the integration branch for the current v0.3 release candidate.
- Focused changes should be developed on short-lived branches and opened as pull requests into `v0.3`.
- Split broad work by semantic layer: interface copy/layout, behaviour/safety, documentation/media, then release hygiene. Do not mix unrelated fixes merely because they touch the same file.
- Do not push release tags or version bumps for every unmerged iteration. While the milestone is open, release-candidate builds report `v0.3` and changes accumulate in the consolidated v0.3 changelog section.

## Evidence gate

Stable mutating recommendations need vendor documentation or reproducible evidence across independent systems, bounded downside, and rollback. Weaker hardware/software techniques belong behind explicit experimental acknowledgement; harness-specific runtime tuning remains advisory rather than automated.

## Validation baseline

Before opening a pull request, run:

```bash
python3 -m compileall -q sparktuner tests
python3 -m unittest discover -s tests -q
ruff check sparktuner tests
bash -n install.sh sparktweak dgxgb10tweak
python3 sparktuner setup --dry-run --yes --allow-non-gb10 --no-update-check
python3 sparktuner doctor --allow-non-gb10
```

For guided-interface changes, also capture or inspect the real terminal flow at standard and compact sizes and regenerate affected README media.

## Releases

A v0.3 release is created only after the integration branch is reviewed, validated, merged into `main`, and approved by the maintainer. The release should use one annotated `v0.3.0` tag from the merged commit, release notes, checksums, and verified assets. The deleted v0.3.0–v0.3.3 pre-releases were preview/scan artifacts, not an ongoing patch series; do not recreate them before the merged release.
