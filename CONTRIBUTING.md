# Contributing

## Current milestone flow

- `main` is the published stable line.
- `main` contains the reviewed v0.3.0 GB10 release.
- `v0.4` is the integration branch for the next generic cross-hardware/local-AI milestone.
- Focused changes should be developed on short-lived branches and opened as pull requests into the appropriate integration branch.
- Split broad work by semantic layer: interface copy/layout, behaviour/safety, documentation/media, then release hygiene. Do not mix unrelated fixes merely because they touch the same file.
- Do not push release tags or version bumps for every unmerged iteration. Changes should accumulate in the appropriate milestone changelog section before release.

## Evidence gate

Stable mutating recommendations need vendor documentation or reproducible evidence across independent systems, bounded downside, and rollback. Weaker hardware/software techniques belong behind explicit experimental acknowledgement; harness-specific runtime tuning remains advisory rather than automated.

## Hardware validation and the promotion pathway

Most targets ship without validation on physical GB10, RTX, AMD, Intel, or Apple Silicon hardware. Community hardware validation is the highest-value contribution this project accepts, and it follows a fixed three-tier ladder:

1. **Experimental** — mechanism documented but evidence validation-limited, conflicting, or single-system. Ships behind the experimental acknowledgement and is never automatic.
2. **Recommended (opt-in)** — vendor documentation *or* reproducible evidence across independent systems, bounded user-chosen downside, exact rollback. Visible in the main menu but still user-selected, never automatic.
3. **Default-on Recommended** — everything in tier 2, plus a downside bounded at zero or near-zero for users who never run the affected workload (a ceiling that allocates nothing, a pure addition). Applied in guided and noninteractive setup automatically.

### What a validation pull request must contain

- **Exact hardware**: board/GPU/chip name, memory size and topology (integrated/discrete, unified memory), firmware version where relevant.
- **Exact software**: OS and version, kernel version (`uname -r`), driver version, the systemoptimiser commit used.
- **Exact commands run**, including the apply command and every flag.
- **Before/after measurements** with `systemoptimiser bench` (memory bandwidth plus `--benchmark-command` tokens-per-second where possible) across enough repetitions to show noise — a single pair of numbers is not evidence of causation.
- **Rollback verification**: output showing `reset` restored the exact original values.
- **Scope statement**: which systems the evidence does and does not generalise to (one laptop model is not all laptops).

Single-system measurements can justify moving a target *into* experimental or improving its documentation, but promotion out of experimental needs either vendor documentation or reproduction on independent systems — ideally two reporters with different hardware in the same PR thread.

### How to submit

- Open a **hardware validation report** issue first with the evidence above; maintainers will say which tier the evidence supports before you write code.
- Validation-only contributions (measurements, corrections, contradicting results) are as valuable as code — contradicting evidence is especially welcome and will be documented honestly rather than hidden.
- Do not add harness/engine-specific automation: this project tunes the operating system and hardware, not llama.cpp, Ollama, vLLM, MLX, or ROCm internals.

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

A release is created only after the integration branch is reviewed, validated, merged into `main`, and approved by the maintainer. The v0.3 release uses one annotated `v0.3.0` tag from the final reviewed `main` commit, release notes, checksums, and verified assets. The deleted pre-merge v0.3.x pre-releases were preview/scan artifacts, not an ongoing patch series; do not recreate those tag names as a patch series.
