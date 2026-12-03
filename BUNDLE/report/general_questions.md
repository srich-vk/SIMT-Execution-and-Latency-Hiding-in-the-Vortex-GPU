# General design questions alongside themes 1–5

Each question is a general design choice, not an application.

For every question:
- **Trade-off:** why both sides cost something.
- **Already known:** what our runs show, if anything. Our numbers are from `experiments/results.csv`; ids like M-028 are in `evidence/*.jsonl`.
- **On Vortex:** how to test it. Knobs and files were checked at commit 3fb83fda.
- **Feeds:** which of themes 1–5 it informs:
  1. edge vs cloud
  2. SIMD vs SIMT
  3. SoC vs PCIe
  4. diverse workloads
  5. latency vs parallelism

### 1. Hide latency, or avoid it?

- **Trade-off:**
  - Each extra warp costs a full register context (Vortex: 32 integer + 32 FP registers per thread, `sim/simx/constants.h:71`) plus buffer state.
  - Each extra KB of cache or scratchpad shortens the latency to be hidden, but only for data that is reused.
  - Tolerance pays when there is spare parallel work; avoidance pays when there is reuse.
- **Already known** (16 warps × 4 threads):
  - Growing the data cache from 16 to 64 KB changed nothing for vecadd, sgemv, raycast or conv3 (1.00×), but made mstress 1.26× faster. Shrinking it to 8 KB slowed mstress (0.93×).
  - Turning on L2 changed speed by at most 5% (M-024).
  - Adding warps from 1 to 8 gave 3.2–11.9×.
  - So for these kernels hiding beat avoiding, except for the reuse-heavy gather (mstress). That is also the kernel that got *slower* with more warps.
- **On Vortex:**
  - Equal-area pairs: N more warps vs the cache or scratchpad size that costs the same synthesised area, across the kernel set.
  - Scratchpad-tiled vs cached versions of the same algorithm.
  - Vortex has no memory prefetcher. Searching `hw/rtl`, `sim`, `docs` and `VX_config.toml` for "prefetch", "next line" and "stream buffer" finds only generic elastic pipeline buffers (`hw/rtl/libs/VX_stream_buffer.sv`) and a comment inside the atomic-operations unit (`hw/rtl/cache/VX_amo_unit.sv:136`). The prefetching side therefore comes from literature.
- **Feeds:** 1, 5.

### 2. Should the hardware manage the machine, or the compiler and programmer?

- **Trade-off:**
  - A dynamic scoreboard, hardware caches and hardware reconvergence spend area and power on every instruction, but cope with unknown latencies and data-dependent control.
  - Compiler scheduling, scratchpads and explicit copies are cheaper, but need predictable latencies and more software effort.
- **Already known:**
  - Kepler moved dependency tracking for fixed-latency maths from hardware to the compiler (W3-001).
  - On Vortex, the compiler already removes hardware divergence handling in the stock diverge kernel by if-converting its branches (M-007).
- **On Vortex:**
  - Scratchpad vs cache for the same algorithm (shared-memory-tiled sgemmx vs naive sgemm; `LMEM_SIZE`).
  - The hardware split/join stack vs compiler predication: Zicond on/off and the commented `-vortex-branch-divergence` flag (`tests/regression/common.mk:70,73`), set through a clang wrapper.
  - The scoreboard's area share from synthesis.
  - Vortex has no statically scheduled mode, so that side comes from literature.
- **Feeds:** 1, 2.

### 3. How often should a core switch between threads?

- **Trade-off:**
  - Switching every cycle hides short latencies, but needs many ready contexts.
  - Switching only on a long stall needs few contexts, but exposes short stalls.
  - Issuing from several threads in the same cycle needs more issue ports and register-file bandwidth.
- **Already known:**
  - Vortex picks a fetch warp every cycle. Its issue arbiter stays with a warp only while that warp is ready.
  - In the traces, the median run of consecutive issues by one warp is 1 instruction in all 12 kernels (M-033). In effect it switches every cycle.
  - Issuing from two warps per cycle (issue width 2) at 8 warps gives a median 1.15× (M-022).
- **On Vortex:**
  - Single-issue switching every cycle vs multi-issue via `ISSUE_WIDTH`. Issue width also adds functional units, and adding only LSU blocks crashes SimX, so the comparison is confounded.
  - Switch-on-stall is not configurable; literature only.
- **Feeds:** 5.

### 4. Should the threads of a group move in lockstep, or progress independently?

- **Trade-off:**
  - A reconvergence stack is small and keeps lanes together. But threads of one warp cannot make separate progress; spin locks between them can deadlock (W2-003).
  - Per-thread program counters (Volta's independent thread scheduling) remove that, at the cost of per-thread state and more complex scheduling.
- **Already known:**
  - Vortex keeps a per-warp reconvergence (IPDOM) stack (`sim/simx/wctl_unit.cpp:104-158`) and has no per-thread PC (V035).
  - Lanes lost to divergence stay flat as warps grow (F4 holds for 6 of 7 testable kernels).
- **On Vortex:**
  - The independent side can't be tested.
  - The lockstep side can be costed: stack depth is NUM_THREADS − 1, with area from synthesis as warp width grows.
  - The independent side comes from literature.
- **Feeds:** 2.

### 5. Wide and slow, or narrow and fast?

- **Trade-off:**
  - The same throughput comes from more lanes at a lower clock and voltage, or fewer lanes at a higher clock.
  - Lower voltage cuts energy per operation sharply, but more lanes cost area and leakage, and wide datapaths can't stay full on small or divergent work.
- **Already known:**
  - Width helps regular kernels almost linearly.
  - Divergent and irregular kernels lose lanes (5 kernels at or below 75% at 16×4).
  - We have no clock or energy data.
- **On Vortex:**
  - Synthesis and timing analysis per width give area and maximum clock.
  - Switching activity gives power at the library's single voltage.
  - Voltage scaling comes from literature (W4-014..026).
  - `PLATFORM_CLOCK_RATE` (default 400 MHz) changes the core-to-memory clock ratio in SimX.
- **Feeds:** 1, 2.

### 6. How much memory bandwidth per unit of compute?

- **Trade-off:** bandwidth costs pins, power and packaging, while compute is comparatively cheap area. The ratio decides which kernels can run at full speed.
- **Already known:**
  - At 32×16, 8 kernels are memory-bound by the cache and DRAM counters (dcache read hit under 60%, at least 50 DRAM requests per 1000 cycles).
  - sgemv is capped by dcache request throughput.
  - The rest are limited by issue or by functional units.
- **On Vortex:**
  - Sweep `PLATFORM_MEMORY_PEAK_BW` (default 460 GB/s) and memory type (HBM2, HBM3, GDDR6) against cores × lanes.
  - Measure each kernel's operations per byte from the counters and locate where each one switches from compute-bound to memory-bound.
  - Fully runnable in SimX. The cost side needs synthesis for compute and an external figure for memory.
- **Feeds:** 1, 3, 4.

### 7. Fixed or flexible per-thread resources?

- **Trade-off:**
  - Allocating registers per kernel (NVIDIA-style) lets heavy kernels take more registers at the cost of fewer warps.
  - A fixed allocation (Vortex: 32 + 32 registers for every thread) wastes register file on light kernels and caps heavy ones, but is simpler hardware.
  - The same question applies to shared memory per thread block.
- **Already known:** Vortex limits resident thread blocks by shared-memory slots (`sim/simx/cta_dispatcher.h:96-115`).
- **On Vortex:**
  - Shared-memory size per thread block vs resident blocks, using tile sizes in our own kernels.
  - Compare the registers each kernel actually needs (compiler output) with the fixed 64, giving the wasted register-file fraction.
  - Flexible register allocation itself can't be tested.
- **Feeds:** 1, 5.

### 8. Fetch an instruction stream, or configure a dataflow fabric?

- **Trade-off:**
  - A SIMT core fetches, decodes, schedules and checks dependencies for every warp instruction.
  - A spatial (dataflow) fabric is configured once and then streams data. That is cheaper per operation on regular loops, but has fixed capacity and handles irregular control poorly.
- **Already known:**
  - In diverge, 24% of issued instructions are branches.
  - In sgemv, 49% are loads and stores, 30% FP and 20% integer ALU (address and loop work).
- **On Vortex:**
  - From the instruction traces, measure per kernel what share of issued instructions do no useful arithmetic (control, addressing, synchronisation). That is the ceiling on what spatial execution could save.
  - The dataflow side comes from prior work (DICE, W4-106).
- **Feeds:** 2.

### 9. Treat every lane alike, or exploit values that are identical across threads?

- **Trade-off:**
  - Many values are the same in every thread of a warp: base addresses, loop counters, kernel arguments. In sgemv, for example, every lane loads the same `x[col]`.
  - Running such work once on a scalar path saves lanes and register-file energy, but adds a datapath and compiler analysis.
- **Already known:** Vortex only has a compiler annotation for uniform values (`sw/kernel/include/vx_intrinsics.h:25`) and a vote intrinsic that tests uniformity (`:395`). I found no scalar datapath.
- **On Vortex:**
  - Count per kernel how many issued instructions operate on warp-uniform values, using compiler output or traces that include operands (operand tracing not yet checked).
  - The gain from a scalar path comes from the scalarization studies in Adithya's list, read in full.
- **Feeds:** 2.

### 10. Coarse or fine synchronization?

- **Trade-off:**
  - Barriers across a whole thread block are simple, but make every warp wait for the slowest one.
  - Finer synchronization (split arrive/wait, per-warp sync, atomics) overlaps work, at the cost of hardware state and programming effort.
- **Already known:** Vortex has 8 hardware barriers (`VX_config.toml:61`). Atomics are an extension, off by default (`:30`). async_barrier uses split arrive/wait.
- **On Vortex:** the same algorithm written with full barriers, split barriers and atomics (enabled through CONFIGS) in our own kernels, measuring idle and cycles as warps grow.
- **Feeds:** 4, 5.

### 11. Greedy or fair warp selection?

- **Trade-off:**
  - Staying on one warp keeps its data hot in the cache and reaches long-latency operations sooner.
  - Round-robin spreads progress evenly, so warps reach memory at the same time. That changes cache thrashing and how much latency overlaps.
- **Already known:**
  - Vortex uses GreedyRR up to 8 warps per issue slice and GreedyMatrix (least recently granted) above (`sim/simx/core.cpp:113`). Neither can be selected.
  - The greedy hold rarely lasts: median run of 1 instruction.
- **On Vortex:**
  - No policy knob. The only lever is warps per slice crossing 8, which is confounded with issue width.
  - Mostly literature: greedy-then-oldest and cache-conscious scheduling (W4-076, W4-091), two-level scheduling (W4-102).
- **Feeds:** 5.

### 12. Fixed silicon, or reconfigurable hardware?

- **Trade-off:**
  - Vortex was built as a soft GPU on FPGAs: 32 cores on a Stratix 10, 25.6 GFLOPS at 200 MHz (S033, S034).
  - Reconfiguration lets each workload get its best machine shape, but FPGA logic is slower and less efficient than an ASIC.
- **Already known:** each kernel's best configuration differs, and one shared configuration costs up to 1.31× (mstress) (M-028).
- **On Vortex:**
  - Per-workload best vs shared configuration (in hand).
  - The ASIC side via Yosys/ASAP7.
  - FPGA vendor tools are not on this node, so the FPGA-vs-ASIC efficiency gap comes from literature.
- **Feeds:** 1.

---

**How far Vortex can answer each question:**

| Coverage | Questions |
|---|---|
| Fully, in SimX (cost side needs synthesis) | 1, 6 |
| Partly | 2, 3, 5, 7, 8, 9, 10, 12 |
| Mostly literature | 4, 11 |
