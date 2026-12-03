# Outlines: final report and 12-minute talk

> **Note (3 Dec):** section A below is superseded by `survey_structure.md` (the five-level structure). The slide outline in section B will be redone on that structure.

Both build on what exists in `BUNDLE/`. Every number below comes from `report/simx_workloads.pdf` (computed from `experiments/results.csv`). Each section names the files to draw from.

**Framing:** the assigned project (SimX study of warps and threads) is the core. The team's survey question, "What should an ideal GPU scheduler look like?", is how we interpret it. The survey follows the 2 Dec decision: the 9 clusters as sections, deep on C7, C4, C0, C6 and C2, short on C1, C3, C5 and C8. The starred questions 4.5 and 5.2 anchor it.

---

## A. Final report (about 20–25 pages plus appendices)

**Working title:** Understanding SIMT Execution and Latency Hiding in the Vortex GPU, and what it says about an ideal warp scheduler

### 0. Abstract (½ page)

The question, the method, three findings, and the answer to "when does parallelism hide latency, and when does it saturate?".

### 1. Introduction (1 page)

- The assigned statement.
- Our research question: what an ideal GPU scheduler should look like, judged on the latest Vortex.
- A simple model to test: throughput ≈ min(issue width, W·R/(R+L)), where R is work between stalls and L is the latency.
- Contributions:
  - 27-kernel sweep;
  - counter-based limiter classification;
  - two hidden pipeline limits found;
  - a study map for 221 questions.
- Sources: `inputs/project_statement.md`, the earlier `HANDOFF.md` §2.

### 2. Platform and method (1½ pages)

- **Platform:** Vortex 3fb83fda vs the 2021 paper (version differences are the V-items with a `v30` field). We use SimX, 1 core, RV32.
- **Workloads:** 27 stock kernels in 8 classes (6 OpenCL). Sizes are fixed per kernel. How classes were assigned: from source and disassembly, not the kernel name.
- **Sweep:**
  - E1 grid: 18 warp × thread configs;
  - Phase 3: latency, issue width, cores, cache, instruction buffer and problem size;
  - diagnosis reruns: D1–D3, X5fq8 (FPU queue size 8), D2dq8 (dispatch queue size 8);
  - traces (X7).
- **Counters:** what idle, occupancy, simt_util, stalls, IPC and load_lat measure, and their caveats.
- **Validity checks:**
  - 29 old runs reproduce exactly;
  - perf classes do not change cycles;
  - debug builds give the same cycles;
  - total work checked with load and store counts.
- Sources: `NOTES.md`, `experiments/apps.tsv`, `experiments/setup_node04.sh`, report §1 and §8.

### 3. How Vortex executes SIMT code (3–4 pages)

This section answers the statement's "study the microarchitecture". Draw it from `report/microarchitecture.md`.

1. **Warp scheduling.** The fetch pick is the lowest ready warp. The issue arbiter is GreedyRR up to 8 warps per slice and GreedyMatrix above. Issue slices.
2. **The instruction path:** fetch → decode → ibuffer → scoreboard → operands → dispatch (queue credits) → execute → commit.
3. **Dependency tracking:** per-warp, per-register scoreboard, with no bypass.
4. **Divergence:** split/join, the IPDOM stack, and when the compiler if-converts instead (Zicond czero).
5. **The memory path behind load latency:** LSU, the dcache (1 bank at 4 threads), and MSHR/LSU-pending sizes that grow with latency.
6. **Paper vs current source:** a short table of what changed.

Figure to make: one diagram of a warp's path through the pipeline, marking where it can wait.

### 4. Results (6–7 pages)

Sources: report sections in brackets, with their figures.

1. **Warp scaling and saturation** [§2, §4; `wl_warps.png`, `wl_idle.png`]
   - Saturation at 4 warps for 1 kernel, 8 for 9 and 16 for 17.
   - The earlier story holds for 18 of 26.
   - mstress gets slower with more warps.
2. **Threads per warp** [§3; `wl_threads.png`]
   - At 4 warps, cycles fall almost in proportion while idle stays put (F2 holds for 18 of 21).
   - At 16 warps, idle changes by more than 10 points for 9 apps.
   - Fixed 16-thread CTAs cap the gain.
3. **Latency** [§6 F3; `wl_latency.png`]
   - Saturation moves to more warps for 4 of 5 testable apps; vecadd and sgemm reach "≥64".
   - Vortex enlarges the MSHRs and LSU-pending queue with latency; pinning them back costs up to 4.9×.
   - chase.cold measures raw latency.
4. **Divergence** [§6 F4]
   - Lane utilization is at most 75% for 5 kernels and stays flat as warps grow (F4 holds for 6 of 7).
   - The stock diverge kernel is if-converted.
5. **What sets the plateau** [§5, §7, §7b]. The classification and its rules, plus two hidden pipeline structures:
   - FPU in-flight limit of 2: madmax 2.43× faster with 8;
   - dispatch-queue credits: diverge 1.33×, sort 1.57×;
   - sgemv tracks dcache request throughput: issue width 2 gives 1.77×.
6. **Confounds** [§7]
   - Issue width (it also adds units).
   - The arbiter switch (not isolated).
   - Cores (near-linear with L2 on).
   - Cache and instruction-buffer size (little effect).
   - Problem size.
7. **Behaviour over time** [§7c; `wl_timeline.png`]
   - Mostly one steady phase (IPC coefficient of variation 0.02–0.13).
   - Visible structure in ocl_bfs, ocl_nw and ocl_srad.
   - The issuing warp changes almost every cycle.

### 5. When does parallelism hide latency, and when does it saturate? (1–1½ pages)

The direct answer to the statement.

- **Hiding:** extra warps fill idle cycles while they add independent work, roughly until W·R/(R+L) reaches the issue rate. The evidence is idle falling, plus the latency runs.
- **Saturation:** it comes from the first structure to run out:
  - issue slots (IPC ≈ 0.8 at width 1);
  - FPU in-flight results;
  - dispatch-queue credits;
  - dcache request throughput;
  - available work (occupancy);
  - divergence (lost lanes that warps cannot recover).
- **Degradation:** cache contention, as with mstress.
- Use the mechanism table, report §11.

### 6. Toward an ideal scheduler: the survey (6–8 pages)

Source: `report/answer_sheets.md` and `data/question_methods.csv`. Each subsection takes the cluster's key questions, the evidence-backed answers, and the open gaps.

- **Deep sections (about 1½ pages each):**
  - C7 latency hiding, divergence and returns;
  - C4 purpose, useful work and the unit of execution (★5.2);
  - C0 objectives and workload variety (★4.5);
  - C6 static vs run-time knowledge;
  - C2 levels, scale and evaluation.
- **Short sections (about ½ page each):** C1 change over time, C3 memory and budget, C5 sharing and worst cases, C8 weighing goals. These rest mostly on literature, and the section says so.
- **Closing:** what our measurements say an ideal scheduler for Vortex would need:
  - awareness of unit credits and in-flight limits;
  - throttling for contended memory;
  - divergence that warps cannot fix.
- Also state what no simulation here can decide: energy, heat, area, multi-tenancy.

### 7. Limitations (½ page)

- SimX is cycle-approximate, with 1 core.
- Sizes were chosen for runtime.
- Fixed-CTA stock apps; raycast has no real self-check.
- Rules added after looking at the data (memory corroboration, dispatch queue, FPU).
- The arbiter switch and the dcache port could not be isolated.
- Traces cover one configuration.

### 8. Conclusion (½ page)

### Appendices

- A: per-app table (report §4).
- B: run inventory, failures, reproducibility (`NOTES.md`, report §8).
- C: question study map summary (counts by method and status).
- D: how to rebuild everything (scripts list).

---

## B. Slide deck: 12 minutes, 12 slides (about 11½ min) plus backup

| # | Slide | Time | Content | Visual |
|---|---|---|---|---|
| 1 | Title | 0:20 | Title, names, course | — |
| 2 | The question | 0:45 | Do more warps or wider warps hide latency? When do they stop helping? Our angle: what an ideal scheduler needs | The throughput formula, one line |
| 3 | Vortex in one picture | 1:15 | A warp's path: fetch pick (lowest ready warp) → ibuffer → scoreboard → dispatch queue → units; split/join for divergence | Pipeline diagram (to make) |
| 4 | Method | 1:00 | SimX at 3fb83fda; 27 kernels in 8 classes, fixed work; 18 warp × thread configs plus latency/issue-width/cores; 29 old runs reproduced exactly | Table of classes with kernel counts |
| 5 | More warps: saturation depends on the workload | 1:30 | Saturation at 4/8/16 warps for 1/9/17 kernels; idle falls then flattens; mstress gets slower | `wl_warps.png` (crop to 6 representative kernels) |
| 6 | What sets the plateau | 1:30 | Issue slot; FPU in-flight limit (madmax 2.43×); dispatch-queue credits (diverge 1.33×, sort 1.57×); dcache requests (sgemv 1.77× at issue width 2); memory; work | Bar chart of rerun speedups (to make) |
| 7 | Wider warps and divergence | 1:15 | Threads add work per instruction (near-linear at 4 warps), not hiding; divergent kernels lose a fixed share of lanes (≤75%) that warps don't recover | `wl_threads.png` crop + lane-utilization line |
| 8 | Latency moves the knee | 1:15 | Saturation shifts to more warps with +100…+400 cycles (4 of 5); Vortex quietly enlarges MSHR/LSU queues; pinning them costs up to 4.9× | `wl_latency.png` |
| 9 | Over time | 0:45 | Mostly one steady phase; launch boundaries cheap; the issuing warp changes almost every cycle | `wl_timeline.png` (4 panels) |
| 10 | Answer to the statement | 1:00 | Parallelism hides latency until the first structure saturates; list the structures; degradation from contention | One-line rule plus the limiter list |
| 11 | What an ideal scheduler needs (★4.5, ★5.2) | 1:00 | Workloads differ in what binds (one config costs up to 1.31× vs each app's best); the warp is the smallest unit, so lanes lost to divergence can't be recovered by scheduling; credit and contention aware | Small table: limiter → what a scheduler could do |
| 12 | Limits and takeaways | 0:30 | SimX, 1 core, stock apps; 3 takeaways | — |

**Backup slides** (for questions):
- issue width vs arbiter confound;
- cores and L2;
- cache and instruction-buffer size;
- problem size;
- reproducibility and determinism checks;
- the question graph and how much of it is evidenced;
- dispatch-queue table for all 27 apps.

**To prepare:**
- slide 3 pipeline diagram;
- slide 6 rerun bar chart;
- cropped versions of the 27-panel figures for slides 5 and 7;
- split the 12 slides between the two speakers (about 6 minutes each).
