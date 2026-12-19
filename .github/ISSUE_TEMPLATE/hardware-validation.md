---
name: Hardware validation report
about: Measured evidence for or against an optimisation on real hardware — this is how targets get promoted from experimental
title: "[validation] <target> on <hardware>"
labels: validation
---

## Target and proposed tier

<!-- e.g. macgpu, amdmem, power, thp — and whether you believe the evidence supports experimental, recommended opt-in, or default-on -->

## Hardware

- Board/GPU/chip:
- Memory size and topology (unified/discrete):
- Firmware version (where relevant):

## Software

- OS and version:
- Kernel (`uname -r`):
- Driver version:
- systemoptimiser commit or version:

## Exact commands run

```bash
# apply command with every flag, bench commands, reset command
```

## Before/after measurements

<!-- paste bench output: memory bandwidth and, where possible, tokens-per-second via --benchmark-command; include repetitions so noise is visible -->

## Rollback verification

<!-- output showing reset restored the exact original values -->

## Scope statement

<!-- which systems this does and does not generalise to; one machine is not all machines -->

## Contradicting evidence

<!-- especially welcome: measurements where the optimisation did nothing or made things worse -->
