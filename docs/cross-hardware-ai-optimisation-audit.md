# Cross-hardware local-AI optimisation audit

Date: 2026-12-13  
Scope: DGX Spark/GB10, NVIDIA RTX 20/30/40/50 and RTX PRO Blackwell, Apple Silicon/macOS, AMD Radeon/Ryzen/RDNA/ROCm/Strix Halo, generic Linux, Omarchy, and multi-GPU/multi-node systems.

## Executive verdict

The strongest *new* evidence does not mostly point to more aggressive clock or voltage control. It points to:

1. **Software/kernel currency:** AMD PerfOpt, RDNA3.5 kernel fixes, current ROCm/llama.cpp/vLLM/MLX kernels, NVIDIA R570/R580 driver baselines, and Blackwell-native quant kernels can dominate manual tuning.
2. **Phase-aware power tuning:** power caps can cost little decode throughput but materially reduce energy/temperature; the same cap can cost substantial prefill throughput. One universal percentage is impossible.
3. **Memory/cache behaviour:** KV cache size/quantisation, context length, unified-memory ceilings, TTM/GTT configuration, page faults, NUMA locality, and hugepages often matter more than GPU core clocks.
4. **Thermal reality:** RTX memory-junction temperature, stacked-card airflow, GB10 package heat, and passive MacBook cooling can invalidate theoretically good settings.
5. **Topology:** one slow card controls a tensor-parallel group; on PCIe systems, minimal tensor parallelism plus replication often beats one wide TP group. NUMA locality can dominate host-side feeding.
6. **Application-owned knobs:** quantisation, speculative decoding, batching, backend selection, cache flags, and build flags are often the largest wins, but a system optimiser should advise rather than silently set global runtime variables.

## Status legend

- **Added** — already present in the pushed `v0.4` branch.
- **Safe next** — system-level, reversible or read-only improvement suitable for a next implementation batch.
- **Experimental candidate** — potentially positive-EV but requires explicit acknowledgement and hardware validation.
- **Advisory** — high impact but application/runtime/model owned; expose as guidance, not a hidden global mutation.
- **Do not automate** — excluded or unsafe as a general optimiser action.

Evidence confidence: **High** = vendor documentation or repeated controlled measurements; **Medium** = reproducible benchmark repository/controlled single-system evidence; **Low** = forum/anecdotal evidence requiring validation.

## Evidence gate for future addons

Maintainer rule for subsequent implementation:

1. **Read-only detection/advice** may be added when the detection itself is technically reliable, even if the performance evidence is only medium confidence, because it does not mutate the machine.
2. **Normal recommendations/setup choices** require vendor documentation or reproducible evidence across more than one independent system, bounded downside, and a credible rollback path.
3. **Any mutating addon with single-system, version-sensitive, forum/anecdotal, or otherwise incomplete evidence must stay in the experimental section**, even when the expected value looks positive.
4. **Runtime/model/backend-owned settings remain advisory** unless the utility manages a narrowly scoped service/wrapper with explicit consent.
5. **Security-weakening, firmware, undocumented persistence, voltage/clock-curve manipulation, and non-reversible mechanisms are excluded by default** regardless of benchmark upside.

This means rows marked “safe next” below are safe only in the form stated there. A row described as a diagnostic is not approval to turn the underlying mechanism into a normal tuning target.

---

## 1. What is already added in `v0.4`

| # | Area | Already implemented |
|---:|---|---|
| A01 | Cross-platform | Hardware/OS/kernel/platform inventory and platform-gated target plans |
| A02 | Cross-platform | Guided TUI plus fallback wizard, final exact review, and experimental acknowledgement |
| A03 | Cross-platform | Dry-run planning and target validation before mutation |
| A04 | Cross-platform | First-observed baseline rollback and managed-file restoration |
| A05 | Cross-platform | Ctrl+C target-boundary cancellation and interrupted-apply rollback |
| A06 | Cross-platform | Local/manual/discovered multi-host SSH planning with green-light preflights |
| A07 | Cross-platform | OpenSSH ProxyJump relay mode without turning the relay into an unattended agent |
| A08 | Cross-platform | Consent-based update checker and transactional update failure handling |
| A09 | Cross-platform | Read-only `doctor` diagnostics rather than unconditional tuning |
| A10 | GB10 | Maintainer-directed 2200 MHz GB10 GPU clock ceiling, customisable and reversible |
| A11 | GB10 | Cortex-X925 P-core-only 3000 MHz cap; E-core floor interactions documented |
| A12 | GB10 | Headless `multi-user.target` option |
| A13 | GB10 | Service-reduction presets and firmware metadata refresh separation |
| A14 | GB10 | EFI display-memory reservation (`Auto`/0.5 GiB) with unsupported-firmware guards |
| A15 | GB10 | Memory watermark/min-free tuning plus non-lethal pressure/fragmentation watchdog |
| A16 | GB10 | Guarded opt-in OOM mode with GPU/process evidence, TERM-before-KILL, cooldowns and rate limits |
| A17 | GB10 | earlyoom retained only as configurable conventional-memory backstop |
| A18 | GB10 | SSH deliberately not strongly OOM-protected because inference children inherit protection |
| A19 | GB10 | CPPC `auto_sel_mode` explicit experimental target |
| A20 | GB10 | NVIDIA coherent-memory mode explicit experimental target |
| A21 | GB10 | ConnectX topology, rail, state and MTU diagnostics; no network mutation |
| A22 | GB10 | Fan/headless safety checks, firmware status, throttle/temperature diagnostics |
| A23 | Linux | Storage read-ahead tuning persisted through udev |
| A24 | Linux | Transparent-hugepage `never` experimental target, off by default |
| A25 | Linux | `linuxpower` through power-profiles-daemon on non-Omarchy systems |
| A26 | Linux/Omarchy | Omarchy detection and refusal to fight Omarchy-owned per-source power policy |
| A27 | NVIDIA PCIe | RTX family/compute-capability inventory for RTX 20/30/40/50-class cards |
| A28 | NVIDIA PCIe | CUDA driver/runtime inventory and Blackwell software-currency warnings |
| A29 | NVIDIA PCIe | PCIe width/generation, power-cap, clock, VRAM, memory-clock and memory-temperature inventory |
| A30 | NVIDIA PCIe | VBIOS-bounded experimental per-GPU power caps with validation and rollback |
| A31 | NVIDIA PCIe | Per-GPU clock ceilings with first-observed per-GPU rollback |
| A32 | NVIDIA PCIe | NVIDIA persistence-mode target |
| A33 | NVIDIA PCIe | Kernel-log scanning for Xid, fallen-off-bus and GSP instability |
| A34 | NVIDIA PCIe | Phase-aware warning that decode and prefill respond differently to power/clocks |
| A35 | NVIDIA PCIe | Multi-GPU topology/matched-setting guidance and mixed-cluster preflights |
| A36 | NVIDIA PCIe | Explicit datatype/kernel guidance: Turing FP16/INT8, Ampere BF16, Ada FP8, Blackwell FP8/NVFP4 |
| A37 | Apple | Apple Silicon/macOS platform detection and total-memory/wired-limit/power inventory |
| A38 | Apple | Experimental immediate `iogpu.wired_limit_mb` ceiling with memory-headroom validation and rollback |
| A39 | Apple | Experimental charger power-mode control through `pmset` with rollback |
| A40 | Apple | Deliberate non-persistence of the wired-memory sysctl rather than hidden LaunchDaemon behaviour |
| A41 | AMD | AMD DRM/ROCm inventory, VRAM/GTT reporting, PCIe and thermal/power diagnostics |
| A42 | AMD | Experimental `power_dpm_force_performance_level` control with rollback |
| A43 | AMD | Experimental `power1_cap` control constrained to factory/current verifiable values |
| A44 | AMD | Per-card AMD power-cap selection and microWatt validation |
| A45 | AMD | Experimental TTM/GTT shared-memory ceiling through managed modprobe configuration |
| A46 | AMD | Initramfs regeneration/rollback handling for TTM configuration |
| A47 | AMD | Explicit non-automation of undervolting, OverDrive unlocking, fan control and BIOS carve-outs |
| A48 | AMD/Linux | ROCm/HIP/Vulkan/RADV environment variables treated as runtime-owned rather than globally exported |
| A49 | Safety | RepoBeagle/static scanning, no telemetry, no hidden network endpoints, no credential persistence |
| A50 | UX | Evidence/risk labelling, progressive disclosure, and default-off experimental choices |

---

## 2. Safe next implementation candidates

These are the best next batch because they are either read-only diagnostics or reversible system changes with bounded risk.

| # | Hardware | Improvement | Evidence / expected value | Confidence | Proposed status |
|---:|---|---|---|---|---|
| B01 | AMD iGPU | Detect Linux 7.4+/backported AMD PerfOpt capability and explain when it is active | PerfOpt bypasses IOMMU translation for eligible iGPU memory access; Phoronix reports up to about 18–23% AI/LLM improvement depending on hardware/workload | Medium | Safe next: doctor detection/advisory |
| B02 | AMD iGPU | Warn when kernel is below RDNA3.5/KFD minimums: Ubuntu HWE 6.17.0-19.19+, OEM 6.14.0-1018+, generic 6.18.4+ | AMD ROCm documentation says missing KFD fixes can cause queue/memory failures or unpredictable behaviour | High | Safe next: doctor gate |
| B03 | AMD iGPU | Detect `amd_iommu=off`/`iommu=pt` boot state | Community tests show some gains from disabling IOMMU, but it weakens DMA isolation; Linux 7.4 PerfOpt is the safer path | High for risk, Medium for gain | Safe next: warn, do not change |
| B04 | AMD | Detect deprecated `amdgpu.gttsize` and advise migration to `ttm.pages_limit` | Kernel documentation marks `gttsize` deprecated; current AMD docs use TTM pages limit | High | Safe next: doctor migration notice |
| B05 | AMD | Detect `ttm.page_pool_size` and show permanently reserved memory | Community configs use it, but it removes memory from the OS even when idle | High | Safe next: doctor warning |
| B06 | AMD | Show current TTM pages limit as GiB and percentage of RAM, plus calculated OS headroom | Prevents users mistaking pages for bytes/GiB | High | Safe next: inventory improvement |
| B07 | AMD | Validate/write TTM configuration only when TTM is actually present in initramfs, matching AMD `amd-debug-tools` behaviour | Official `amd-ttm` conditionally regenerates initramfs; unconditional regeneration is unnecessary on some systems | High | Safe next: reduce reboot/boot risk |
| B08 | AMD | Expose each card’s `power1_cap_min/default/max` in TUI before choosing a cap | RX 7900 XTX evidence shows factory floors differ (303 W default/272 W floor in one card; 315 W default/283 W floor in another) | High | Safe next: UX correctness |
| B09 | AMD | Offer “lowest accepted cap” and measured-efficiency presets rather than only 90% | Controlled RX 7900 XTX sweep: 272 W cost ~2.2% throughput but saved ~7.9% energy/token and 8 °C junction in one setup | Medium | Safe next: UX/preset improvement |
| B10 | AMD | Allow `--amd-device` for `amdpower`, not just `amdpowercap` | Mixed AMD/iGPU+dGPU systems need per-device control | Medium | Safe next: feature parity |
| B11 | AMD | Add optional persistent power-cap service only when explicitly requested | Current runtime cap resets at reboot; persistence is useful but changes boot behaviour | Medium | Experimental candidate, not default |
| B12 | AMD | Add ROCm kernel error scan for GPU resets/page faults in `doctor` | RDNA instability can masquerade as a tuning regression | High | Safe next: diagnostics |
| B13 | AMD CPU | Report SMT state and advise against disabling SMT for CPU inference on Strix Halo | Phoronix found SMT beneficial for PyTorch/llama.cpp CPU inference with comparable or better performance-per-watt | High | Safe next: diagnostics/advisory |
| B14 | AMD APU | Read ACPI platform profile and vendor-specific power mode where exposed | Framework/Strix Halo testing shows 120 W often helps 7B+ models, while small models may not benefit | Medium | Safe next: diagnostics |
| B15 | AMD | Prefer `amd-smi` data when present, with sysfs fallback | More consistent power/clock/memory telemetry across ROCm versions | High | Safe next: inventory improvement |
| B16 | Apple | Replace fixed 80% wired-memory default with adaptive RAM-aware guidance | Measured macOS GPU ceilings range from ~74% of 24 GB to ~90.6% of 512 GB; fixed percentages are crude | Medium | Safe next: UX/default refinement |
| B17 | Apple | Strengthen headroom policy toward 8–16 GiB OS reserve, while still allowing explicit expert override | Third-party operational guidance warns against starving macOS; stricter than current 2 GiB hard floor | Medium | Safe next: safety improvement |
| B18 | Apple | Explain `iogpu.wired_limit_mb=0` as “device default”, not failure | Community runbooks show users misread zero as no limit/no support | High | Safe next: doctor clarity |
| B19 | Apple | Detect/report low-power mode separately from charger power mode | Low Power Mode is user policy and should not silently be overridden | High | Safe next: preflight warning |
| B20 | Apple | Detect/report thermal pressure where available | Passive MacBooks can lose ~20–40% sustained throughput; thermal state is a benchmark confound | Medium | Safe next: diagnostics |
| B21 | Apple | Report memory pressure and swap usage before recommending a higher wired ceiling | A higher cap is harmful if the model plus OS already drives swap pressure | High | Safe next: preflight diagnostics |
| B22 | Apple | Classify passive vs active cooling by model where identifiable | MacBook Air sustained inference behaves differently from MacBook Pro/Studio | Medium | Safe next: guidance quality |
| B23 | Apple | Consider explicit opt-in LaunchDaemon persistence for the wired ceiling | Needed by very large-model users, but it is persistent undocumented-sysctl behaviour | Medium | Experimental candidate, never default |
| B24 | NVIDIA RTX | Automatically compare live power draw to configured cap and report “cap engaged / not engaged” | Decode may never reach the cap; users otherwise misinterpret results | High | Safe next: diagnostics |
| B25 | NVIDIA RTX | Warn when memory-junction temperature is high while core temperature looks safe | RTX 3090 evidence: memory junction reached 104 °C while core was ~78.6 °C; one rig fell from 65–67 to 17–20 tok/s under sustained TP load | Medium | Safe next: diagnostics |
| B26 | NVIDIA RTX | Add fan-speed/zero-fan and hotspot inventory | Cooling failure, not software, often causes severe sustained-load collapse | High | Safe next: diagnostics |
| B27 | NVIDIA RTX | Add per-card power floor/ceiling display before applying caps | Prevents invalid percentage choices and explains card-specific VBIOS constraints | High | Safe next: UX correctness |
| B28 | NVIDIA RTX | Label power presets by workload phase: decode-efficiency, balanced, prefill-heavy, maximum | Evidence shows a cap can cost little decode but large prefill throughput | High | Safe next: UX/evidence improvement |
| B29 | NVIDIA RTX | Add cluster symmetry checker: warn if TP peers have mismatched clocks/caps/thermal states | TP groups run at the slowest rank; DGX and RTX evidence both show lockstep/slow-card effects | High | Safe next: cluster diagnostics |
| B30 | NVIDIA RTX | Add optional clock *range* validation rather than only max ceiling | Some users want a stable range for noisy multi-GPU systems; unsupported on many GeForce cards | Medium | Experimental candidate |
| B31 | NVIDIA RTX | Consider explicit NVML VF-offset undervolt experiments | One Linux 3090+3080 Ti measurement reduced pair power 452→358 W with ~7% throughput loss using clock locks plus +150 MHz VF offset | Medium | Experimental candidate only after stability validation |
| B32 | NVIDIA RTX | Do **not** automate memory overclocking; add a doctor note explaining weak benefit/idle-power cost | Sparse/MoE measurement gained only ~1.7–1.8% decode despite a large bandwidth increase, with idle-power cost | Medium | Advisory/negative guidance |
| B33 | NVIDIA RTX | Detect CUDA MPS daemon state and explain when it may help | Databricks reports >50% throughput wins only for very small models/short contexts/high CPU overhead; one-engine baselines often remain faster | High | Safe next: diagnostics/advisory |
| B34 | NVIDIA RTX | Validate driver baseline by GPU generation: R570+ for consumer Blackwell CUDA 12.8-era stacks; R580+ for CUDA 13 vLLM wheels | Version mismatch causes “no kernel image” and broken NVFP4 paths | High | Safe next: preflight diagnostics |
| B35 | NVIDIA RTX | Detect when a newer runtime uses CUDA 13-only wheels and warn before assuming hardware failure | RTX 5090 support is version-sensitive | High | Safe next: preflight diagnostics |
| B36 | GB10 | Parse CPPC feedback counters to estimate delivered frequency, not only `scaling_cur_freq` | Forum evidence showed cores delivering ~1.38/1.0 GHz while reporting 3.9 GHz; fixing kernel/CPPC raised decode ~8–10% | Medium | Safe next: high-value diagnostic |
| B37 | GB10 | Warn that `nvidia-smi` power is only a small portion of wall power on GB10 | Dual-Spark wall measurements show total wall behaviour differs sharply from GPU-reported power | Medium | Safe next: doctor/benchmark caveat |
| B38 | GB10 | Parse NVIDIA thermal-margin fields and thermal zones in `doctor` | NVIDIA documents thermal margin/throttle-reason interpretation | High | Safe next: diagnostics |
| B39 | GB10 | Detect post-firmware service re-enablement and offer reapplication | Forum evidence says OTA updates re-enable some disabled services | Medium | Safe next: doctor/reapply check |
| B40 | GB10 | Inventory deeper debloat opportunities: `snapd`, `packagekit`, DGX telemetry/SOL, `udisks2`, user PipeWire sockets | Framework-agnostic guide says masking is required for some D-Bus/user services; current coverage is conservative | Medium | Experimental candidate for extended service mode |
| B41 | GB10 | Detect whether the 64 KiB kernel is active and explain memory-vs-speed trade-off | 64 KiB pages reduce `vmemmap`, but stock NVIDIA UVM page-table packing can waste memory; no speed gain reported | Medium | Safe next: diagnostic clarity |
| B42 | GB10 | Detect the NVIDIA UVM order-9 fragmentation failure pattern in kernel logs | Open-gpu-kernel issue reports CUDA/graphics context failure despite 50+ GiB free when no order-9 block exists | High | Safe next: doctor diagnostic |
| B43 | GB10 | Add ConnectX idle-power/ASPM guidance | Community measurement attributes ~18–20 W of ~46 W loaded-model idle wall power to CX7; firmware ASPM/EEE do not solve it | Medium | Advisory |
| B44 | GB10 | Detect ConnectX active MTU vs maximum and mismatched peer MTU | Forum/vendor-comment evidence supports jumbo frames on 200G ports, but exact gains are not well measured | Medium | Safe next: diagnostics first |
| B45 | GB10 | Experimental optional ConnectX MTU 9000 target for direct/symmetric links only | Anecdotal performance improvement; network misconfiguration can isolate a host | Medium | Experimental candidate after diagnostics |
| B46 | GB10 | Validate that both/all TP nodes have equivalent CPU/GPU caps before applying one plan | TP runs in lockstep; capping only the head measures nothing and can imbalance the pair | High | Safe next: cluster preflight enhancement |
| B47 | Linux | Extend `thp` from binary never/reset into explicit `never`, `madvise`, and `always` test modes | New evidence shows application-scoped hugepages can help; global `never` is not universally right | Medium | Safe next as explicit experiment |
| B48 | Linux | Keep `madvise`/application hugepages as preferred posture rather than global `always` | llama.cpp server gains up to +21% requests/sec in one controlled test, but THP can fragment or regress other workloads | Medium | Safe next: evidence correction |
| B49 | Linux | Diagnose zram/zswap state and memory pressure instead of tuning blindly | zswap can prevent disk swap I/O; disabling compressed RAM swap can hurt UMA inference | Medium | Safe next: diagnostics |
| B50 | Linux | Do not change swappiness/cache-pressure by default | One UMA laptop study found equilibrium: tuning min-free/watermark/cache pressure gave no throughput change once zram was correct | Medium | Advisory/negative guidance |
| B51 | Linux | Add GPU-to-NUMA-node mapping and locality warnings | Cross-NUMA P2P bandwidth can fall from ~52–56 to ~34–40 GB/s in RTX PRO systems; host threads on wrong socket add bubbles | High | Safe next: diagnostics |
| B52 | Linux | Provide opt-in generated systemd service templates with NUMA binding/CPU pinning for inference services | eBPF measurements show noisy-neighbour interference can cost ~20.5%, while pinning reduced context switches ~96.3% and recovered most throughput | Medium | Experimental candidate, service-scoped only |
| B53 | Linux | Expose IRQ/CPU-noise diagnostic guidance | Kernel launches are host-driven; IRQ/preemption bubbles can drain short decode queues | Medium | Advisory/diagnostic |
| B54 | Linux | Add model-load storage mode guidance: cold NVMe direct I/O vs warm mmap | Multi-system llama.cpp measurements: direct I/O cold loads 16–76% faster on NVMe, but warm mmap often wins | Medium | Advisory |
| B55 | Linux | Detect NVMe vs SATA/network model storage and adjust advice accordingly | Direct-I/O advantage shrinks/reverses on slower or network storage | Medium | Safe next: storage diagnostics |
| B56 | Linux | Offer `linuxpower` fallback through ACPI `platform_profile` only when power-profiles-daemon is absent and user explicitly opts in | Framework/APU testing shows platform profile materially affects sustained power/performance | High | Experimental candidate; avoid desktop-policy conflicts |
| B57 | Linux/Omarchy | Detect newer Omarchy power-profile floor logic and version-specific behaviour | Omarchy now uses `uclamp.min` policy on some platforms rather than naive performance governor | High | Safe next: accurate advice |
| B58 | Multi-host | Add per-host hardware capability matrix output before batch apply | Users need to see why a target is skipped on a mixed GB10/RTX/AMD/Mac cluster | High | Safe next: UX |
| B59 | Multi-host | Add benchmark-before/after hooks rather than claiming improvements | Most evidence is workload- and phase-dependent; users need local proof | High | Safe next: validation UX |
| B60 | Multi-host | Add a compact rollback/apply summary per host and persist it locally on controller | Operational safety for one-shot cluster use | High | Safe next: UX/ops |

That is **60 already-added items** and **60 additional safe/consideration rows** above. The runtime-owned rows below are still important because several are larger wins than system tuning.

---

## 3. High-impact runtime/application advisory items

These should be surfaced in `doctor` or an “application optimisation guide”, not silently exported globally.

| # | Hardware/runtime | Advisory | Evidence / impact | Confidence |
|---:|---|---|---|---|
| R01 | All | Benchmark prefill and decode separately after every change | Power/clock effects are phase-dependent | High |
| R02 | All | Benchmark TTFT, per-stream decode, aggregate concurrency, quality and energy/token | Single tok/s hides regressions | High |
| R03 | All | Use exact engine/model/version pinning for comparisons | CUDA graph and kernel regressions are version-sensitive | High |
| R04 | All | Prefer smaller/quantised weights only after quality validation | Q4 is often near Q8 quality; Q2 can be catastrophic | High |
| R05 | All | Do not equate weight quantisation with long-context speed | On M3 Ultra, FP16 KV cache dominates at long context; Q2 advantage falls from ~4.5× at 1K to ~1.7× at 128K | High |
| R06 | All | Use KV-cache compression/quantisation for long context where supported | Frequently the difference between fitting and not fitting; quality/latency trade-offs remain | High |
| R07 | All | Use prefix/prompt caching for repeated agentic prefixes | Major TTFT reduction; but interaction with speculative decoding needs validation | High |
| R08 | All | Use speculative decoding/MTP where model/runtime support is stable | Examples: DGX single-stream +81% in one measured configuration; RX 7900 XTX 23.8→47.6 tok/s in one rig | Medium |
| R09 | All | Do not assume speculative decoding is universally safe | MTP+prefix-cache quality interactions and some vLLM checkpoint crashes were reported | Medium |
| R10 | All | Tune batching/concurrency before hardware clocks | DGX vLLM aggregate concurrency far exceeds single-stream; Apple MLX independent batching showed ~3.83× real tokens/sec in one test | High |
| R11 | NVIDIA | Use architecture-appropriate kernels/datatypes rather than forcing newest formats | Turing lacks BF16/FP8; Ampere lacks hardware FP8; Ada has per-tensor FP8; Blackwell adds block scaling/NVFP4 paths | High |
| R12 | NVIDIA Blackwell | Prefer genuine NVFP4/FlashInfer-Cutlass paths over emulation/fallback | Vanilla fallback can collapse to ~1.1 tok/s while proper kernels reached ~77.1 tok/s in one DGX comparison | Medium |
| R13 | NVIDIA Blackwell | Check exact CUDA/vLLM/driver combination before diagnosing hardware | RTX 5090 failures historically came from missing sm_120 kernels/wheels | High |
| R14 | NVIDIA | Use FP8 KV cache where validated | Can substantially reduce memory pressure on 32 GB cards | High |
| R15 | NVIDIA | Use `--enforce-eager` only when memory requires it; benchmark CUDA graphs | Graph memory can be the binding constraint, but eager mode may cost performance | High |
| R16 | NVIDIA | For PCIe multi-GPU serving, use the smallest TP width that fits and replicate remaining GPUs where concurrency matters | Controlled 4×3090 vLLM topology test: 2×TP2 reached >1,400 tok/s vs ~600 for 1×TP4 at high concurrency | Medium |
| R17 | NVIDIA | Do not generalise that TP never helps per-stream | Another controlled 4×3090 test showed TP4 per-stream scaling; topology/P2P/engine matter | Medium |
| R18 | NVIDIA | Prefer NUMA-local GPU/process pairing on multi-socket hosts | vLLM now has NUMA binding options; cross-NUMA bandwidth penalties are measurable | High |
| R19 | NVIDIA | Consider CUDA MPS only for small models/short contexts/high CPU-overhead multi-engine workloads | Databricks found narrow positive regimes; independent tests found one engine often still faster | High |
| R20 | NVIDIA/llama.cpp | Consider `GGML_CUDA_NO_PINNED=1` when host freezes/contiguous-page failures are a risk | gpumod reports eliminating a hard-freeze class for ~0.28% throughput cost in its environment | Medium |
| R21 | NVIDIA/llama.cpp | Avoid unified-memory oversubscription unless capacity requires it | It can make generation slightly possible but prefill dramatically worse in controlled tests | High |
| R22 | llama.cpp/Linux | Test `GLIBC_TUNABLES=glibc.malloc.hugetlb=1` per service | Up to +21% requests/sec and ~20% sooner first token in one server-snapshot-heavy workload | Medium |
| R23 | llama.cpp/Linux | Track `LLAMA_SERVER_CACHE_HUGEPAGE` / `--hugepages` support as upstream stabilises | Explicit application-scoped hugepages are safer than global THP changes | Medium |
| R24 | llama.cpp | Update for GQA/KV dequantisation kernel improvements | RTX 4090 long-context decode improved substantially in merged kernel work | High |
| R25 | llama.cpp | Test direct-I/O model loading only where cold-load latency matters | Cold NVMe gains are large; warm-cache reloads can regress | Medium |
| R26 | AMD | Do not globally choose ROCm or Vulkan | Controlled comparisons show quant/model/workload-dependent winners; IOMMU state can distort prefill comparisons | High |
| R27 | AMD | Use architecture-specific builds such as `GPU_TARGETS=gfx1151` | Reduces compile surface and avoids incorrect generic kernel selection | High |
| R28 | AMD/RDNA | Track rocWMMA flash-attention fixes carefully | Some versions fixed long-context decode; others caused severe prefill regressions on gfx1151 | High |
| R29 | AMD/gfx1151 | Evaluate `GGML_HIP_NO_VMM=1` only as a version-specific bug workaround | Community build notes warn HIP VMM corruption on gfx1151 in some combinations | Medium |
| R30 | AMD | Use q8/KV quantisation to fit long contexts in 24 GB-class cards where quality allows | One RX 7900 XTX setup fit 262K context through q8 KV and cache options | Medium |
| R31 | AMD | Use prompt-cache RAM restore where engine supports it | One rig restored a 180K prompt in under a second | Medium |
| R32 | AMD UMA | Prefer automatic/full offload (`-ngl 99` or equivalent) over manual MoE CPU splitting on UMA | One UMA test found expert splitting halved throughput because CPU/GPU share memory anyway | Medium |
| R33 | AMD/Strix Halo | Compare specialised engines (Gufo, strixite, crucible, talus, current llama.cpp) rather than assuming one winner | Same-machine engine comparison found large implementation-dependent differences at 256K context | Medium |
| R34 | Apple/MLX | Use current MLX/mlx-lm kernels | Merged speculative-decoding and batched/quantised-KV kernel improvements are substantial | High |
| R35 | Apple/MLX | Use `--kv-bits`, `--kv-group-size`, `--quantized-kv-start`, and smaller prefill step when appropriate | Saves long-context memory but historically disables some batching/fused paths | High |
| R36 | Apple/MLX | Do not assume quantised KV supports every batching mode | mlx-lm documentation warns quantized KV cache may process requests one at a time in some versions | High |
| R37 | Apple/MLX | Use prompt lookup/speculative decoding where the selected server enables it | mlx-serve vs ds4 measurements showed substantial wall-clock advantage, though engine/quant/speculation are confounded | Medium |
| R38 | Apple | Treat wired-limit increase as capacity enablement, not a speed tweak | It lets large models load; it does not inherently increase tokens/sec | High |
| R39 | Apple | Leave enough memory for macOS; do not chase maximum wired percentage | OS starvation/swap can destroy performance and stability | High |
| R40 | macOS apps | Adapt behaviour to Low Power Mode and thermal pressure | Apple-application guidance recommends reducing load rather than fighting user power policy | High |
| R41 | DGX Spark | Use MTP/speculative decoding for single-stream where quality is validated | Measured examples are large gains | Medium |
| R42 | DGX Spark | Use vLLM concurrency for aggregate throughput, llama.cpp/MTP for some single-stream paths | Measurements show different winners depending on serving shape | Medium |
| R43 | DGX Spark | Validate NVFP4 checkpoint format and kernel path | Emulation/fallback and checkpoint/generation-specific crashes were reported | High |
| R44 | DGX Spark | Watch for coherent-memory WFE/sleep-wait runtime improvements | One forum measurement reports much lower power while waiting, but it is runtime/kernel-level work | Low/Medium |
| R45 | Serving | Tune vLLM `max_num_batched_tokens` / chunked prefill for TTFT-vs-ITL trade-off | Lower improves inter-token latency; higher improves TTFT/throughput | High |
| R46 | Serving | Keep one engine rather than splitting memory across two unless measurements prove otherwise | MPS/time-slicing overhead can exceed the benefit | High |
| R47 | Serving | Measure energy per token, not only watts or tokens/sec | The best throughput point is often not the best efficiency point | High |
| R48 | Serving | Match quantisation to processor execution path, not just file size | RTX 3060 research found tensor/processor-dependent quant behaviour | Medium |
| R49 | Serving | Validate quality with multi-file/editing tasks, not only HumanEval-style tests | Small-card quant damage can be invisible to simple tests | Medium |
| R50 | Serving | Prefer model/runtime improvements before hardware hacks | Several studies show model file/runtime choices dominating power/clock tweaks | High |

---

## 4. Items to keep excluded or handle only with explicit expert acknowledgement

| # | Mechanism | Reason |
|---:|---|---|
| X01 | AMD undervoltage/`pp_od_clk_voltage` automation | Can silently stop applying or alter output without crashing; card-specific and instability-prone |
| X02 | AMD OverDrive/`ppfeaturemask` unlocking | Kernel/driver feature unlock; high support and instability risk |
| X03 | AMD fan-speed control through `pwm1` | AMD kernel documentation explicitly warns not to use it as a fan-control interface |
| X04 | AMD universal clock/power presets | Card, VBIOS, cooling, workload and phase dependent |
| X05 | `amd_iommu=off` automation | Security/DMA isolation loss, VFIO/NPU/USB4 consequences; PerfOpt is the safer direction |
| X06 | `ttm.page_pool_size` by default | Permanently removes memory from the OS; may be useful only for dedicated AI appliances |
| X07 | deprecated `amdgpu.gttsize` as primary control | Officially deprecated; TTM pages limit is the supported direction |
| X08 | BIOS/GART carve-out automation | Firmware/boot risk; AMD says small carve-out plus dynamic GTT is generally preferable |
| X09 | NVIDIA memory overclocking | Weak measured LLM benefit, increased idle power/thermal risk |
| X10 | NVIDIA vBIOS/firmware modification | Irreversible/support risk |
| X11 | NVIDIA GeForce driver-level undervolt automation without validation | VF-offset behaviour is card/workload specific and can crash or destabilise inference |
| X12 | CUDA MPS globally | Helps narrow small-model/multi-process cases but can hurt ordinary single-engine serving |
| X13 | Global ROCm/HIP/RADV environment variables | Application/backend/model dependent; global exports break alternative runtimes |
| X14 | Forcing `performance` CPU governor everywhere | Omarchy evidence shows idle-power cost and even battery-reset issues on some hardware; schedutil plus policy can be better |
| X15 | Fighting Omarchy power-profiles-daemon | Omarchy owns per-source policy and has evolved to `uclamp.min` mechanisms |
| X16 | Global THP `always` | Can increase fragmentation/latency; use application-scoped hugepages |
| X17 | Blindly disabling zram/zswap | Can push idle pages to slow disk and hurt UMA inference |
| X18 | Generic swappiness/cache-pressure preset | Evidence shows little benefit once equilibrium is reached; workload-specific |
| X19 | 64 KiB kernel/UVM packing patch automation | DKMS/Secure Boot/support burden; memory rather than speed benefit; not validated by NVIDIA |
| X20 | ConnectX MTU change without topology/peer validation | Can break direct/fabric connectivity; diagnose first |
| X21 | GB10 manual fan control | NVIDIA says manual fan control is not supported |
| X22 | GB10 aggressive package purging | The forum dry-run cascade removed platform packages; disable/mask rather than purge core desktop dependencies |
| X23 | Apple hidden persistence of undocumented sysctl | Useful to experts, but must be explicit because it survives reboot and is not Apple-documented behaviour |
| X24 | macOS wired limit near 100% RAM | Starves the OS and can make the machine unstable |
| X25 | NUMA balancing disablement as universal Linux policy | Helps some multi-node inference configurations, hurts others |
| X26 | IRQ isolation/kernel command-line changes as default | High support burden and hardware-specific |
| X27 | `GGML_CUDA_ENABLE_UNIFIED_MEMORY` as performance advice | Capacity workaround, not a general performance optimisation |
| X28 | CUDA unified-memory oversubscription | Can cause severe prefill collapse |
| X29 | CUDA graph forcing/unforcing globally | Memory/performance trade-off depends on model/card/runtime |
| X30 | Any “one true backend” recommendation | ROCm/Vulkan/MLX/vLLM/llama.cpp winners are version/model/quant dependent |

---

## 5. Highest-priority next implementation batch

If implementing only the safest next batch, I would prioritise these 20:

1. AMD PerfOpt/kernel-version detection and upgrade advice.
2. AMD deprecated `gttsize`, `page_pool_size`, IOMMU-mode and TTM-headroom diagnostics.
3. AMD `power1_cap_min/default/max` display plus “lowest accepted cap” preset.
4. Per-device `amdpower` selection parity with `amdpowercap`.
5. Conditional initramfs regeneration only when TTM is actually in initramfs.
6. Apple adaptive wired-memory ceiling guidance with stronger 8–16 GiB headroom warning.
7. Apple low-power, thermal-pressure, memory-pressure and swap diagnostics.
8. Apple clear explanation of wired-limit `0` and unchanged non-persistence default.
9. RTX live power-draw versus cap detection (“cap engaged/not engaged”).
10. RTX sustained memory-junction/hotspot/fan diagnostics and TP slow-card warning.
11. RTX workload-phase labels for power presets.
12. RTX driver/CUDA/runtime compatibility matrix for Blackwell/NVFP4.
13. CUDA MPS state detection with narrow-use-case explanation.
14. GB10 CPPC feedback-counter delivered-frequency diagnostic.
15. GB10 order-9 fragmentation/CUDA-context failure log detection.
16. GB10 wall-power caveat and thermal-margin parsing.
17. ConnectX active/maximum/peer MTU diagnostics before any optional MTU mutation.
18. Multi-host TP cap/clock/thermal symmetry preflight.
19. THP `never|madvise|always` explicit experimental modes plus application-scoped hugepage guidance.
20. NUMA/GPU locality mapping and optional service-scoped pinning templates.

## 6. Important corrections to current project assumptions

| Current/earlier assumption | New evidence outcome |
|---|---|
| THP `never` is a generally safer performance experiment | Too broad. Application-scoped hugepages can be a major win; global mode must remain workload-specific. Keep `never` as a test mode, but add `madvise`/guidance rather than treating `never` as universally best. |
| AMD shared-memory tuning should use `amdgpu.gttsize` | No. Kernel documentation marks it deprecated. Current `amdmem` using TTM `pages_limit` is directionally correct. Do not add `gttsize` except perhaps a legacy-compatibility warning. |
| Disabling IOMMU is the main AMD iGPU speedup | It can help, especially prefill, but has security/device consequences. Linux 7.4 PerfOpt aims to provide much of the benefit safely/automatically. |
| Apple wired ceiling is a performance tweak | It is primarily a capacity unlock. It should not be raised unless the model/runtime actually needs it. |
| A single power-cap percentage can represent “efficiency” | False across phases and hardware. Decode can be nearly free at some caps while prefill loses heavily. Label presets by workload and require local benchmarking. |
| ConnectX jumbo MTU is proven high-value | Evidence is still thin/anecdotal. Diagnose first; mutate only as an explicit experiment after symmetric link validation. |
| macOS persistence of wired limit should be added casually | No. It is useful for very large models but persistent, undocumented and potentially memory-starving. Keep it explicit if ever added. |

## 7. Sources used / cross-checked

Key sources consulted during this round include:

- NVIDIA DGX Spark optimisation forum: <https://forums.developer.nvidia.com/t/lets-optimize-dgx-spark/387929>
- DGX Spark GPU-clock wall-power sweep: <https://forums.developer.nvidia.com/t/it-makes-no-sense-to-me-anymore-to-run-my-sparks-above-a-1400-1700-mhz-gpu-clock/379389>
- NVIDIA DGX Spark hardware guide: <https://docs.nvidia.com/dgx/dgx-spark/hardware.html>
- NVIDIA DGX Spark known issues / UMA memory reporting: <https://docs.nvidia.com/dgx/dgx-spark/known-issues.html>
- 64 KiB kernel/display-memory recovery write-up: <https://www.junczys.net/blog/recovering-4-1-gib-dgx-spark/>
- NVIDIA UVM fragmentation issue: <https://github.com/NVIDIA/open-gpu-kernel-modules/issues/1561>
- AMD RDNA3.5 system optimisation: <https://rocm.docs.amd.com/en/latest/reference/system-optimization/rdna3-5.html>
- AMD kernel module parameters: <https://docs.kernel.org/gpu/amdgpu/module-parameters.html>
- AMD PerfOpt measurements: <https://www.phoronix.com/review/amd-perfopt>
- Strix Halo LLM benchmark setup: <https://github.com/lhl/strix-halo-testing/blob/main/llm-bench/README.md>
- Strix Halo engine comparison: <https://www.tgbyte.de/blog/en/five-llm-engines-on-strix-halo/>
- Strix Halo SMT measurements: <https://www.phoronix.com/review/amd-strix-halo-smt>
- RX 7900 XTX tuning evidence: <https://github.com/szafranski/rx7900xtx-llm-tuning> and <https://purinda.com/posts/underclocking-rx-7900-xtx/>
- llama.cpp hugepage measurements: <https://tensward.com/blog/huge-pages-llama-cpp>
- UMA laptop inference optimisation: <https://blog.cuttle.af/laptop-gpu-offload/>
- RTX 3090 power sweep: <https://calebcoffie.com/blog/how-much-do-power-limits-affect-llm-benchmark-tok-s>
- Linux RTX undervolt/clock-lock measurement: <https://pkillsleep.dev/en/labo/undervolt-3090-3080ti/>
- RTX 3090 memory-junction evidence: <https://www.lyth.de/en/three-models-eight-gpus/> and <https://retrivium.ai/journal/rtx3090-llm-memory-junction-thermal-test/>
- 4×RTX 3090 topology measurements: <https://github.com/mtecnic/vllm-topology-bench> and <https://github.com/noonghunna/club-3090/discussions/773>
- RTX PRO 6000 power/topology study: <https://aurorainfra.ai/blog/rtx-pro-6000-blackwell-max-q-vs-600w-benchmarks>
- RTX 5090/vLLM version guidance: <https://gpuwerk.com/blog/vllm-on-rtx-5090/>
- NVIDIA MPS evidence: <https://www.databricks.com/blog/scaling-small-llms-nvidia-mps>
- PCIe/KV-offload bottlenecks: <https://doi.org/10.48550/arxiv.2601.19910>
- MLX M3 Ultra context/quantisation measurements: <https://github.com/ml-explore/mlx/discussions/3209>
- MLX quantised KV/server documentation: <https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/SERVER.md>
- M5 Max operational runbook: <https://github.com/evanwtf/local-llm/blob/main/docs/m5max-runbook.md>
- Apple local-LLM operational guidance: <https://locara.dev/docs/notes/mac-llm-optimization>

## 8. Bottom line

The project already covers most of the **safe system-level core**: reversible clocks/power, memory headroom, service reduction, rollback, platform gating, and evidence-labelled experiments. The largest remaining positive-EV work is not “more knobs”; it is **better detection, correctness, per-device specificity, benchmark guidance, and runtime advice** so users choose the right model/kernel/backend/power point for their actual workload.

Total concrete items catalogued here: **160** (50 already added, 60 further system-level rows, 50 runtime advisory rows), plus 30 explicit exclusions/cautions. The **110 further rows** are the requested 100+ fixes/improvements to add or consider.
