# Level 2 (SIMD vs SIMT): what the literature says, and the Vortex experiments it points to

**Sources:**
- 207 records from 10 gatherers, in `reviews/level2/raw_B{1..5}_{A,B}.jsonl`; the screening logs are next to them.
- The records were not adversarially reviewed, by decision on 3 Dec.
- The numbers below come from records read in full.

**Not used:** numbers the gatherers flagged as unreliable:
- the Kiamarzi slide averages;
- the Maven "×" signs;
- Kapasi's 1.6×;
- the GPUWattch pie shares;
- Horowitz's decoded values;
- the Ventus cross-ISA CPI;
- Sarda's extrapolated Ara2/Spatz figures.

## 1. The general picture

### 1. Vendors run one execution model under different names

Each one runs scalar per-thread code in groups of 4–64 threads, on SIMD lanes that are often narrower than the group.

- **NVIDIA**
  - Tesla runs a 32-thread warp over 4 cycles on 8 lanes.
  - Volta has 4 single-issue sub-cores per SM.
- **AMD**
  - GCN runs wave64 on SIMD16, one instruction every 4 cycles.
  - RDNA runs wave32 on SIMD32 every cycle, and wave64 as two wave32 halves; the compiler chooses per shader.
- **Intel:** Gen9 runs SIMD8/16/32 instructions iteratively on 4-wide FPUs.
- **Arm:** Midgard used per-thread vector SIMD, Bifrost 4-thread quads, Valhall 16-thread warps. Arm's stated reason: utilization "no longer depends on vector length in the shader".
- **Apple**
  - Apple's own words: SIMD-groups "are also known as waves or warps"; the width is 32 on all Apple GPUs (WWDC22 10159).
  - The G13 reverse engineering (a secondary source) shows 32-thread SIMD-groups whose divergence is handled by an execution-mask stack, driven by instructions the compiler emits.

So "Apple = SIMD, NVIDIA = SIMT" is not a difference in execution model. The real differences are:
- (a) warp width against physical lane count;
- (b) who manages divergence:
  - a hardware stack or per-thread PCs (NVIDIA);
  - or mask instructions the compiler emits (the AMD EXEC mask, Apple's mask stack);
- (c) whether there is a scalar/uniform datapath (AMD's scalar ALU, NVIDIA Turing's uniform datapath).

The historical moves went *away* from per-thread vector/VLIW toward this model:
- NVIDIA's vector ISA → scalar ISA at Tesla;
- AMD VLIW4 → GCN;
- Arm Midgard → Bifrost.

The reason each time: utilization depended on the compiler finding vectors inside each thread.

### 2. Efficiency comes from sharing one front end across many lanes

- **Hameed (ISCA'10):**
  - a RISC CMP spends about 140 pJ per instruction, and functional units are about 6% of energy;
  - with 16-way SIMD, the functional units are still only about 10%.
- **Spatz:**
  - issuing to the vector unit costs 0.12 pJ per element, because one instruction feeds 4 MACUs for 4 cycles;
  - a MAC costs 7.9 pJ on the vector unit against 13.1 pJ on four scalar cores (a 40% reduction).
- **Maven (65 nm layouts):**
  - a multi-lane vector tile is 16% smaller than a MIMD tile;
  - a multi-core vector tile is 20% larger;
  - so the saving appears only when the lanes share one control unit.
- **AccelWattch:**
  - the first active lane costs 31× each additional lane;
  - register file + static + constant power is 55% of total on Volta and 67.7–70.7% on Pascal/Turing.
- **Vortex's own papers:**
  - On FPGA, going from 4W-4T to 2W-8T costs +69% LUTs and registers for +20% on sgemm.
  - In 15 nm synthesis, the most power-efficient point is few warps × 32 threads, except for BFS. Memories dominate power.

### 3. Divergence makes width costly

- **Fung (MICRO'07):** lane utilization is 82.7% at 4 wide, 71.8% at 8 wide and 49% at 16 wide, with ideal memory.
- **VWS (ISCA'15):** going from 32 to 4 threads per warp helps divergent apps but slows convergent ones, through memory convergence slip and fetches that rise almost linearly. No single width is best.
- **Lashgar:** the best warp size is 1–2× the SIMD width.
- **Dale (2026, Pascal → Blackwell):**
  - k-way divergence costs about k×;
  - 32-way divergence costs 28–31× at any occupancy: "occupancy hides latency rather than issue count".

### 4. Hardware stack vs compiler predication is close to even on average

- **Lee (MICRO'14, Kepler silicon):**
  - predication-only code with uniformity checks runs within 2.7% of the stack, and 11.3% slower without the checks;
  - 50% of branches turned out uniform at run time;
  - the production compiler's limited if-conversion makes 6 of 24 kernels faster and 11 slower, with no change on average.
- **SCALE, Kapasi:** masking wins for short conditionals and branching wins for long ones.

### 5. Warps wider than the lanes (temporal execution) cost little

- **Lucas (TACO'15):** a 32-thread warp run over 8 cycles on 4 lanes, against spatial SIMT:
  - about 6% faster on divergent kernels;
  - 5.9% faster on coherent kernels;
  - 9.5% lower EDP.
- Fully temporal execution, with each warp bound to one lane, loses 7.3%.
- Tesla, GCN and Gen9 all ship this arrangement.

### 6. Many narrow vs one wide at equal lanes depends on vector length and regularity

- **Ara2:**
  - 8 cores × 2 lanes is more than 3× faster than 1 core × 16 lanes on a 32³ matrix multiply, with 1.5× better energy efficiency;
  - the wide single core wins at vector lengths of 128–256.
- **"Threads or Vectors?" (CF'26, slides only):** the vector design wins on regular compute; the SPMD multi-core wins on irregular access, reductions, divergence and dependent nested loops.
- **Maven:** the multi-core speed advantage mostly disappears once area is counted, except on the most irregular kernel.

### 7. Much SIMT work is redundant across threads

- **Lee (CGO'13):**
  - 29% of static instructions are scalarized;
  - executed operations fall 23–29%;
  - registers fall 20% at warp 4 and 33% at warp 32.
- **ispc:** without `uniform`, programs run at a geometric mean of 0.45× the speed.
- **Lucas:**
  - 30.3% of instructions are warp-uniform;
  - scalarization plus 4-lane temporal execution gives a 19.6% mean speedup.
- **In shipping parts:** AMD's scalar unit and NVIDIA Turing's uniform datapath.

### 8. Latency hiding follows Little's law

- **Volkov:** warps needed per scheduler ≈ latency × throughput / 32, which is 5–9 warps from G80 to Maxwell.
- **Gebhart:** 6–8 active warps hide ALU and shared-memory latency.
- **RDNA:** a WGP needs 128 threads to fill its ALUs, against 512 for two GCN CUs (the same 128 lanes).

## 2. What Vortex can and cannot test

Vortex master has no vector ISA, so the explicit-vector side cannot run, and there is no SIMD-vs-SIMT head-to-head on Vortex.

What Vortex *can* test are the components that the literature shows decide the comparison: findings 2–8.

These need an RTL change, so they are out of scope:
- vector memory instructions;
- a scalar/uniform datapath;
- dynamic warp formation and compaction;
- per-thread PCs;
- a different scheduling policy.

## 3. Experiments

### V1. Warp width vs lane utilization

| | |
|---|---|
| Sources | Fung, VWS, Lashgar, Mahesri, Dale |
| Vortex setup | NUM_THREADS 2–32 at a fixed warps × threads total |
| Kernels | all 27 |
| Measure | simt_util; cycles per unit of work; dcache requests |
| Expected (from the literature) | Type D loses utilization as width grows; A/B gain; memory-bound kernels are U-shaped (Meng) |
| Status | **The data exist** (E1, 31 configs × 27 apps), so this is re-analysis only. Caveat: the stock kernels' fixed 16-thread CTAs cap the 32-thread points. |

### V2. Warps needed to hide latency

| | |
|---|---|
| Sources | Volkov, Gebhart, RDNA |
| Vortex setup | NUM_WARPS 1–64 × latency 0/100/200/400 (E1, L1, L1p), plus a new dependent-chain microkernel that gives Vortex's own latency × throughput |
| Kernels | the latency apps, plus the microkernel |
| Measure | the knee in cycles and idle |
| Expected (from the literature) | the knee near latency × issue rate, moving right as latency grows |
| Status | **Mostly exists.** The microkernel is new. |

### V3. Hardware stack vs compiler predication

This is the NVIDIA-style (hardware) vs AMD/Apple-style (compiler mask) axis.

| | |
|---|---|
| Sources | Lee MICRO'14, SCALE, Kapasi, Dale |
| Vortex setup | A compiler wrapper builds the kernels with: Zicond on/off (`common.mk:71`); the `-vortex-branch-divergence` mode (`common.mk:74`, its meaning not yet checked); different `-vortex-branch-opt` levels |
| Kernels | all 27, plus 2 microkernels: (a) branch length × taken fraction; (b) k-way divergence, k = 1…NUM_THREADS |
| Measure | cycles; instructions; divergent branches; simt_util |
| Expected (from the literature) | about even on average; predication wins on short branches and loses on long ones; k-way cost linear in k |
| Status | **New builds.** Every build must print PASSED and pass a disassembly check, since a mode that removes split/join may make results wrong rather than slower. |

### V4. Warp wider than the lanes (temporal SIMD)

| | |
|---|---|
| Sources | Tesla, GCN, Gen9, Lucas, Lashgar, Xiang |
| Vortex setup | NUM_THREADS = 32; NUM_ALU/FPU/LSU_LANES = 32/16/8/4; NUM_WARPS = 4/8/16 |
| Must pin | Pin FPU_QUEUE_SIZE, the LSU queue and pending sizes, DCACHE_WORD_SIZE and LMEM_NUM_BANKS. All of them are derived from the lane count (`VX_config.toml:139,143,158,281,384`), and FPU_QUEUE_SIZE alone was already shown to matter by up to 2.43×. |
| Kernels | about 12 kernels spanning A–E |
| Measure | cycles; thread-ops per cycle; stalls |
| Expected (from the literature) | with 8 or more warps, the loss is well below the lane ratio; area falls (V7) |
| Status | **New SimX runs.** The RTL ALU/FPU units do take lane counts, so area can be synthesized. |

### V5. Many narrow cores vs one wide warp, at equal lanes

| | |
|---|---|
| Sources | Maven, Ara2, Spatz, "Threads or Vectors?", Dabbelt |
| Vortex setup | 16 lanes in total: 1 core × 16 threads, 2 × 8, 4 × 4, 8 × 2; L2 on; the same warps per core. Splitting cores also changes the total dcache: keep the per-core size and state that. |
| Kernels | about 15 kernels spanning A–E |
| Measure | cycles; and per area, once V7 has run |
| Expected (from the literature) | wide wins on A/B; narrow multi-core wins on C/D/E; per area favours wide |
| Status | **New runs.** 8 cores, and 1 thread per warp, have never run here, so smoke-test them first. The per-area half waits on synthesis. |

### V6. Redundant uniform work

| | |
|---|---|
| Sources | Lee CGO'13, ispc, Lucas, Turing |
| Vortex setup | Measurement only: the instruction mix from the existing traces (control, address and integer share in FP kernels), plus a static count of warp-invariant instructions |
| Kernels | the 11 traced kernels |
| Measure | the uniform share of issued instructions |
| Expected (from the literature) | about 25–30%, which is the ceiling on what a scalar path could save |
| Status | Depends on `isa_dynamic_mix.csv`, which is still uncommitted and awaiting your keep/discard decision. The traces carry no operand values, so uniformity can only be estimated statically. |

### V7. Area and energy vs width

| | |
|---|---|
| Sources | Hameed, Horowitz, Spatz, AccelWattch, the Vortex papers |
| Vortex setup | Area: Yosys + OpenSTA on Nangate45, per module, at NUM_THREADS 4/8/16/32 × NUM_WARPS 4/8, plus the V4 lane points. Power: switching activity (SAIF) from RTL simulation of sgemm, vecadd and diverge. |
| Kernels | sgemm, vecadd, diverge |
| Measure | area and power per module; per lane |
| Expected (from the literature) | the share of front end + register file per lane falls as width grows; masked lanes still burn the shared power |
| Status | **Blocked until one end-to-end run works.** Synthesis has never completed here, the Verilator RTL simulation is not built, and cvfpu/hardfloat were skipped. |

## 4. Order

1. V1 and V2 re-analysis (no new runs).
2. Smoke tests: 1 thread per warp, 8 cores, lanes below threads, each compiler-flag build.
3. V3, V4 and V5 SimX runs.
4. One end-to-end synthesis + SAIF run, then V7 and the per-area halves of V4 and V5.
5. V6 alongside.

Each run's result is compared against the "Expected" line above. Where Vortex disagrees, we record the condition that differs (memory model, CTA size, pinned queues), not a vote between the two.
