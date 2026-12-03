# Big-picture analysis: themes 1–5 (theme 6 dropped)

Our numbers are SimX measurements: `report/simx_workloads.pdf`, evidence M-011..M-035. Chip figures come from the sources listed at the end. Anything not checked is marked *(unverified)*.

## 2. SIMD vs SIMT: first fix the premise

- **"Apple uses SIMD instead of SIMT" is mostly a naming difference.**
  - Apple's GPUs run threads in *SIMD-groups* of 32. The SIMD width is 32 on all Apple GPUs.
  - Metal kernels are written per thread, exactly like CUDA. That is the SIMT programming model running on 32-wide SIMD hardware, which is what an NVIDIA warp is.
  - NVIDIA, AMD, Apple and Vortex all do "SIMT model on SIMD lanes". Vortex's `NUM_THREADS` is that SIMD width.
- **The real contrast** is the SIMT model against an explicit vector model (AVX, RISC-V V, Ara, Spatz), where the compiler or programmer sees vectors and there are no per-thread masks.
- **Within SIMT hardware, the real design choices are:**
  - warp width;
  - how divergence is handled (mask stack, predication, or per-thread PCs);
  - whether uniform values get a scalar path;
  - how much the front end is shared.

**What our data says about width** (the only one of these choices we can test directly):

- **Wider warps amortize the front end.** At 4 warps, going from 2 to 32 threads per warp cuts cycles almost in proportion (about 15× for most apps), while the fetch, decode, schedule and scoreboard work stays per warp. Energy per useful operation should fall the same way. That is the efficiency argument for wide SIMD under SIMT.
- **Width loses lanes to divergence.**
  - Five kernels run at or below 75% lanes active.
  - diverge_large falls to about 62% once warps are 4 or more threads wide.
  - More warps never win those lanes back: lane share stays flat across 1–32 warps.
- **Width loads the memory system.** One warp load becomes T requests:
  - sgemv gains only 4.55× and mstress 2.03× from 2 to 32 threads;
  - idle rises with T at 16 warps for 9 apps;
  - sgemv's plateau follows dcache request throughput.

**Verdict:** neither is objectively better. Wide SIMD under SIMT wins on regular, dense, coalesced work, because per-lane control cost falls. It loses on divergent and irregular work. The edge-relevant questions are **how wide** and **what helps when lanes go idle** (scalar paths, compaction), not "SIMD or SIMT".

**For perf/W:** Apple publishes no TOPS or power figures for the M5's per-core neural accelerators. A vendor-number perf/W comparison of Apple against NVIDIA isn't possible yet; only third-party measurements could provide one.

## 1. Edge vs cloud: what actually sets the ceilings

- **Power envelope** (datacenter and desktop numbers from the sources below):

  | Chip | Power | Memory bandwidth | Compute | Compute per watt |
  |---|---|---|---|---|
  | H200 | up to 700 W | 4.8 TB/s HBM3e | about 1,979 dense FP8 TFLOPS | about 2.8 TFLOPS/W |
  | B200 | about 1,000 W (some sources say 1,200 W) | 8 TB/s | about 4,500 dense FP8 TFLOPS | about 3.75–4.5 TFLOPS/W |
  | RTX 5090 | 575 W | 1.79 TB/s GDDR7 | 170 SMs, 680 tensor cores, 744–750 mm² | – |

  An M5-class chip sits in a power class one to two orders of magnitude lower *(unverified: Apple publishes no TDP)*.
- **Workload size.** Edge work is smaller (batch 1, latency-bound). Our work-limited cases show what that does:
  - sgemv's 256 rows can't fill more than 256 hardware threads;
  - ocl_nw keeps only 8.7 of 32 warps busy;
  - one shared configuration costs some apps up to 1.31× against their own best.
  - Small workloads cannot use many warp slots, and warp slots (registers, buffers) cost area and power.
- **Latency hiding needs warps in proportion to latency.**
  - With +0/+100/+200/+400 cycles of added memory latency, saturation moves from about 8–16 warps to 16–32 or more (4 of 5 testable apps).
  - Vortex also quietly enlarges its MSHRs and LSU queue as latency grows; pinning them costs up to 4.9×.
  - Implication: a chip on higher-latency shared memory needs more warps *and* more outstanding-request capacity to keep up. That is the expensive part on a power budget.
- **The cheap wins come before more warps.**
  - At 1 issue slot, most kernels saturate at 8–16 warps.
  - Small structures then set the plateau: the FPU's 2 in-flight results (madmax 2.43× faster with 8), dispatch-queue credits (sort 1.57×, diverge 1.33×), and the dcache request port (sgemv).
  - For an edge design, balancing these small queues buys 1.3–2.4× without adding warps or lanes.
  - That is the efficiency lever. Cloud designs instead buy throughput with wide matrix units and HBM bandwidth.

## 3. SoC vs PCIe

- **What differs:**
  - where data lives: unified memory vs copies over PCIe;
  - launch path and latency;
  - memory technology: LPDDR in an SoC vs GDDR7 or HBM on a card (1.79–8 TB/s above).
- **What our data shows:** launch boundaries *inside* the device are cheap. pathfinder's 127 launches show as 126 gaps of only 50–100 cycles.
- **What it doesn't show:** SimX counts device cycles only. Host-side transfer and launch over PCIe are not measured, and the Vortex paper describes Vortex as a PCIe soft GPU.
- **Implication:**
  - Our kernels run 0.1–150 M cycles, about 0.1–150 ms at 1 GHz. At the small end, PCIe transfers and host launches can easily dominate. That favours an SoC with unified memory for small, latency-bound (edge) work.
  - A PCIe card wins when data stays resident and kernels are large and bandwidth-bound, where HBM's bandwidth matters.
  - Measuring the crossover needs an end-to-end (host + transfer) timer, which we don't have.

## 4. Diverse application microbenchmarks

27 kernels in 8 classes show that **what binds depends on the workload class**:

| Workload class | What limits it |
|---|---|
| Streaming | The issue slot (IPC about 0.8) |
| Dense FP | The FPU in-flight limit |
| Irregular / gather | Memory: dcache hit below 60%, high DRAM traffic. mstress even slows with more warps (cache contention). |
| Divergent | Lost lanes |
| Branchy integer | Dispatch-queue credits |
| Small inputs | Work |

That is why a single "best" configuration doesn't exist (up to 1.31× loss), and why an edge chip tuned for one workload class looks different from a cloud chip serving all of them.

## 5. Latency vs parallelism within one execution model (the core result)

- Extra warps hide latency, roughly per Little's law, **until the first structure saturates**:
  - issue slot;
  - FPU in-flight results;
  - dispatch credits;
  - dcache request port;
  - available work.
- Past that point more warps add nothing, or hurt through contention (mstress).
- More threads per warp do more work per instruction. They don't hide latency: idle stays put at 4 warps.
- Divergence is a fixed tax that more warps can't remove.
- Over time, kernels run as one steady phase, and the scheduler switches warp almost every cycle.

## Sources (retrieved 3 Dec 2026)

- Apple SIMD width 32: [WWDC22 10159](https://developer.apple.com/videos/play/wwdc2022/10159), [Apple dev forum](https://developer.apple.com/forums/thread/762656), [Metal.jl docs](https://metal.juliagpu.org/stable/api/kernel/)
- Apple M5 neural accelerators, no TOPS published: [Apple Newsroom](https://www.apple.com/newsroom/2025/10/apple-unleashes-m5-the-next-big-leap-in-ai-performance-for-apple-silicon), [Engadget](https://www.engadget.com/computing/apples-m5-chip-pushes-ai-performance-with-new-neural-accelerators-193745702.html)
- RTX 5090: [TechPowerUp review](https://techpowerup.com/review/nvidia-geforce-rtx-5090-founders-edition), [Tom's Hardware](https://www.tomshardware.com/pc-components/gpus/nvidia-geforce-rtx-5090-review), [StorageReview](https://www.storagereview.com/review/nvidia-geforce-rtx-5090-review-pushing-boundaries-with-ai-acceleraTion)
- H200 / B200: [NVIDIA H200](https://www.nvidia.com/h200), [SemiAnalysis B200 vs H200](https://inferencex.semianalysis.com/chips/b200-vs-h200), [Glenn Lockwood B200](https://glennklockwood.com/garden/processors/b200)
