# NOTES — workload sweep (HANDOFF_workload_sweep.md) and study of all 221 questions

Running log of decisions, per-app arguments, failures, and anything that disagrees with the handoff.
If the repo disagrees with the handoff, the repo wins (handoff rule 7).

## 3 Dec 2026 — environment (node04)

- **Machine differs from the handoff:** Rocky Linux 8.10, 64 CPUs, 376 GB RAM, glibc 2.28, no sudo, no
  containers (user namespaces disabled). The handoff's apt/Ubuntu steps do not apply. Full record:
  `experiments/setup_node04.sh`; shell environment: `experiments/env_node04.sh`.
- Vortex **3fb83fda** (shallow fetch of the pinned commit; a full clone was too slow on this link).
- **Sources outside GitHub (user request):** softfloat, ramulator and cocogfx submodules and ramulator's
  argparse dependency came from the Software Heritage archive by pinned SHA, and were checked
  byte-identical to GitHub's tarballs of the same SHAs. Not possible for: the prebuilt toolchain's 50 MB
  parts (jsDelivr mirrors the repo but refuses files over its size limit; no other mirror found), and
  ramulator's yaml-cpp 0.7.0 / spdlog 1.11.0 (tags not resolvable on Software Heritage); those came from
  GitHub.
- Toolchain v3.0.3, ubuntu/focal builds. The "focal" LLVM actually needs GLIBC_2.34 and GLIBCXX_3.4.29;
  all LLVM and pocl ELFs were patchelf'd to a glibc 2.34 sysroot (conda `sysroot_linux-64=2.34`) with
  DT_RPATH. The riscv32 gcc runs natively but needs libmpfr.so.6 (from conda).
- Host compiler: conda gcc 12.4 via wrappers in `/scratch/sricharan.v/vxbin` that add `-pthread` (conda's
  glibc 2.17 sysroot keeps pthread out of libc; SimX's link fails otherwise) and, for OpenCL host links
  only, the glibc 2.34 loader (libpocl needs it). Regression host programs are unaffected.
- **python3 must be >= 3.7.** System python3 is 3.6.8; `ci/gen_config.py` then fails and
  `tests/regression/common.mk:27` silently replaces CONFIGS, dropping every `-DVX_CFG_*`. The env puts
  python 3.11 first. The driver also checks each log's merged flag list for the intended W and T
  (status `CFGERR` otherwise).
- `make` (all) stops in `hw/` ("cannot resolve the AFU memory port count"); RTL is not needed.
  Built: third_party, software, sim/simx.
- cmake 4.x cannot configure ramulator's yaml-cpp 0.7; pinned cmake 3.31.
- `OCL_ICD_LIB_DIR` defaults to an Ubuntu path in `tests/opencl/common.mk`; set to the conda ocl-icd.

**Gates (all passed):**
1. Smoke: `blackbox --app=vecadd --warps=4 --threads=4 --perf=1` → PASSED with PERF lines.
2. Reproducibility: the bundle's own `run_sweep.sh`, plan `E1 4 4 0 1 vecadd,sgemm,sgemv,diverge` →
   cycles 350980 / 787621 / 185813 / 11340968, and every other CSV counter, identical to the old rows
   (different machine, OS, host compiler and glibc).
3. OpenCL: `--app=opencl/psum` → PASSED with PERF lines (pocl calls `vx_device_dump_perf`; the PERF lines
   come after "PASSED!").

## Driver (`experiments/run_sweep2.sh`)

- Same plan-line format and CSV columns as `run_sweep.sh`; optional 7th field for Phase 3 variants
  (`cfg=`, `cores=`, `l2=`, `perf=`, `args.<app>=`). Variant runs get their own `exp` label, because the
  CSV key has no column for them.
- One build dir per worker (`$VORTEX_HOME/build_wNN`). Not shared: apps that share a build dir can
  rebuild SimX under each other (shared stamp file and `.tmp`), per the source survey.
- Every run also writes all PERF key=values to `<csv>.perf.jsonl` (instruction mix, dcache and memory
  classes), so nothing printed is lost while the handoff's CSV columns stay unchanged.
- Probe rows (default sizes) are in `results_probe.csv` with exp `P0`, so they never collide with the
  E1 keys of the main sweep (`results.csv`).

## Disagreements with the handoff (repo wins)

- hotspot / srad default options are swapped in the handoff table. Repo: `ocl_hotspot` `-r 32 -c 32 -y 1 -i 4 -b 4`,
  `ocl_srad` `-r 32 -c 32 -n 2`.
- `stencil3d` Makefile default is `-n32-b2` (no space); probed with `-n32 -b2`.
- psum default is `-n16` (handoff says `-n1024`); transpose default is `-width=128 -height=128` (handoff `-n16`).
- **Latency knob side effect** (source survey): a non-zero `PLATFORM_MEMORY_LATENCY` also enlarges
  `DCACHE_MSHR_SIZE` (16→64 at 200) and `LSU_PENDING_LIMIT` (32→256). The old E2 rows carry this.
  Phase 3 adds L1p (MSHR and LSU pending pinned) to separate the two.

## 3 Dec — extra checks before Phase 2 (advisor review)

- **Non-default configs reproduce exactly.** 25 old rows rerun with `run_sweep2.sh` (scratch CSV), all
  identical in cycles, instrs, idle, occupancy, simt_util, scrb stalls, load latency, branches and
  divergent: E1 at 32×4, 16×16 and 1×2 (vecadd, sgemm, sgemv, diverge); E2 at +400 (4 warps) and
  +200 (16 warps); E3 (default issue width) at 32×8; E4 diverge_loop/diverge_large at 4×2 and 16×8.
  So `-DVX_CFG_*` overrides (warps, threads, issue width, latency) take effect on this build.
- **Config guard** now reads SimX's own `sw/runtime/simx_config.stamp` after each run and requires
  every intended flag as an exact token (status `CFGERR` otherwise); the stamp is copied next to the log.
- **PASS rows without counters** (`ocl_stencil`, `ocl_kmeans` print PASSED but no PERF lines) get status
  `NOPERF`; logs with more than one `PERF: instrs=` block get `MULTIPERF` (not counted until checked).
  All 31 probe logs with counters have exactly one block.
- **PoCL cache:** each worker has its own `POCL_CACHE_DIR` on /scratch. `ocl_nw` at 8×4 gave identical
  cycles (63783) with a cold and a warm cache.

## 3 Dec — Phase 1 (probe) and app selection

Probe: 38 candidates at 4×4, issue width 1, default sizes (`experiments/results_probe.csv`, exp `P0`).
Then one source-reading agent per app (`experiments/app_sizing_reports.json`) reported what each option
means, whether size is total or per thread, how the launch maps onto W×T, the self-check, the compiled
branches (objdump), and multi-launch behaviour. Proposed sizes are then checked by real runs (`S0` rows in
`experiments/results_sizing.csv`) at 1×4, 1×16, 4×4, 4×32, 32×16 before Phase 2.

**Kept (27 incl. the 6 old apps), with args and class in `experiments/apps.tsv`.** Classes corrected
from the source where the handoff's guess was wrong: dropout and arith are streaming maps; sort and jacobi
are dense (rank sort, row GEMV); conv3 is a stencil; mstress is an irregular gather; uniform_ld is a
memory-latency kernel with real divergence; dotproduct is a block reduction; ocl_cfd is irregular.

**Structural limits recorded, not hidden:**
- Several stock apps hard-code their CTA / work-group size and the runtime refuses a CTA larger than
  W×T: sgemmx, async_barrier, ocl_hotspot, ocl_nw (16 threads). They cannot run at 1×4, 2×4 or 4×2;
  those rows are recorded as FAIL with this reason, and their warp scaling is read from the t=16 curve
  (1×16 onward). At T=32 their 16-thread CTAs fill half a warp (lane utilization ≤ 50% by construction).
- ocl_cfd and ocl_srad: the host caps the local size at 16, so they use `-b {T16}` (= min(T,16)); at T=32
  half of each warp is idle by construction.
- Multi-launch apps (pathfinder 1023 launches, ocl_srad 18, ocl_pathfinder 16, ocl_nw 31, ocl_bfs, ocl_cfd,
  ocl_hotspot 4): PERF counters are dumped once at the end (one `PERF: instrs=` block per log; checked).
- raycast prints PASSED without comparing against any reference (source reading). Kept as the main
  strongly divergent app; every claim using it carries this caveat.
- ocl_bfs prints "Passed!"/"Failed!" after a real CPU-reference comparison; the driver accepts "Passed!".
- ocl_bfs input is fixed (graph4k.txt); total work is fixed but cannot be scaled.

**Dropped (with reason):**
| app | reason |
|---|---|
| chase, chase.cold | single thread by design (grid=1, block=1): W and T have no effect. Used only as a latency probe in Phase 3 (L1). chase.cold default args were invalid (`-i` must be ≤ elements); valid: `-b131072 -i1024 -c` |
| wsync | always launches exactly one warp; occupancy 1 at any W |
| bfs (regression) | work fixed at a 91-vertex graph (~20k cycles); no option scales it |
| softmax | -n sets rows and columns; filling 512 lanes needs N ≥ 512, where its own self-check fails (errors from N=256) |
| stencil3d | Makefile default `-n32-b2` lacks a space; `-b` is not a valid option; CTA fixed at 8 threads |
| sgemm2 | CTA = t² ≥ 16 threads and no other gain over sgemmx/sgemm; dropped to save time |
| ocl_saxpy, ocl_spmv, ocl_blackscholes | host hard-codes local size 1: each work-item is a 1-lane CTA, so T has no effect (simt_util = 1.0 in the probe) |
| ocl_lud, ocl_backprop, ocl_transpose | fixed 16-item work-groups plus launch/barrier-bound tiny CTAs; covered by kept apps of the same class |
| ocl_psum | its order-sensitive 6-ULP self-check caps n at ~2048, too small (~0.15M cycles) |
| ocl_histogram | needs EXT_A (atomics), off by default: clBuildProgram fails |
| ocl_stencil, ocl_kmeans | PASSED but no PERF lines printed |

## 3 Dec — X7 (behaviour over time) dropped

Time-resolved data needs SimX's debug trace (`blackbox --debug`, converted by `ci/perfetto.py`); PERF
counters are end-of-run totals only. The debug build does not compile in this environment:
`sw/common/util.h:36` defines a 2-argument `__assert` macro, and conda's glibc 2.17 `<assert.h>`
(no `_ASSERT_H_DECLS` guard) later declares the 3-argument `__assert` function ("macro passed 3
arguments"). Pre-including `<assert.h>` does not help with these headers. Fixing it would mean swapping the
host sysroot while the sweeps are building against the current one, so X7 is not run. Questions 4.3.1-4.3.3,
5.3.5 and 8.3.1 are left to literature/reasoning and marked "not measured here" in the question map.

## 3 Dec — multi-core PERF format

With `--cores=N` each core prints `PERF: coreK: ...` lines and then aggregate lines without a prefix;
the aggregate `cycles` is the maximum over cores. The CSV parser reads the aggregate lines (checked on a
2-core vecadd run). Phase 3 runs X3 variants under labels `X3c1/X3c2/X3c4` (L2 on).

## 3 Dec — Phase 2 complete

- 27 apps × 18 unique (W,T) configs (the handoff's "19" counts one overlap twice: W1∪W2∪T1∪T2 = 6+6+3+3).
  486 E1 rows: 471 PASS, 15 FAIL. All 15 failures are the expected ones: sgemmx, async_barrier, ocl_hotspot,
  ocl_nw, ocl_bfs at 1×4, 2×4 and 4×2 (fixed 16-thread CTA > W×T; the runtime rejects the launch).
- Occupancy below 80% of the configured warps (rule 4 flag) in E1: ocl_nw at 8–32 warps (5.9–22.9 active
  warps), sgemv at 32×16, 16×32, 32×32 (256 rows cannot fill > 256 hardware threads), vecadd 32×2 (24.6),
  and chase.cold everywhere (one thread by design). These points are marked work-limited in the report.
- Old E1 rows of the 4 original apps were reused (same key); diverge_loop/diverge_large were rerun as E1 and
  compared with the old E4 rows in the report's checks.
- Phase 3 (L1, L1p, I1, P4/P7, X3, X4, X5, X8) runs concurrently on a second set of build dirs (`build_pNN`).

## 3 Dec — Phase 3 and extra families

All plan lines PASS except the expected fixed-CTA failures (Phase 3 has no new failures). Labels in
`results.csv` (key columns are unchanged, so variants are named by `exp`):
- `E2` latency +100/+200/+400 × warps 1–32 at 4 threads (old E2 rows reused up to 16 warps);
  `L1p` same at +0/+400 with `DCACHE_MSHR_SIZE=16`, `LSU_PENDING_LIMIT=32` pinned (latency-0 values).
  Check: L1p at +0 equals E1 in all 36 runs.
- `I1` issue width 2 and 4 at 8/16/32 warps × 4 threads, all 27 apps.
- `P4`/`P7` `--perf=4` (dcache) and `--perf=7` (memory) at 4×4, 16×4, 32×16: cycles identical to `--perf=1`
  in all 162 runs (handoff P1 VERIFY: confirmed). Full counter text per run in `results.csv.perf.jsonl`.
- `X3c1/X3c2/X3c4` 1/2/4 cores with L2 on, 4/8/16 warps × 4 threads, 11 apps (same total work).
- `X4d8/X4d64` dcache 8 KB / 64 KB; `X5ib1/2/8` ibuffer depth; `X8s/X8l` problem size; `X8w` warm chase.
- 64 warps: `E1 64 4` vecadd and sgemm — see report section 7 for the outcome.
- **Added after a counter anomaly:** `X5fq8` (`VX_CFG_FPU_QUEUE_SIZE=8`, default 2). Nine apps matched none
  of the handoff's five limiter rules: full occupancy, 40–77% idle, scoreboard stalls near 100%, FU stall
  counters at 0%. `sim/simx/fpu_unit.cpp:521-522` admits an FPU op only while results in flight are below
  `FPU_QUEUE_SIZE` (= 2), against an 8-cycle FMA. Rerun at 4/16/32 warps: madmax 2.43×, sgemmx 1.53×, mixfu
  1.50×, async_barrier 1.25× faster at 32 warps; controls sort and sgemm unchanged. Added as a sixth,
  clearly marked rule in the report.
- Classification rule tweak: work-limited uses occupancy < 80% of 32 at 32×16 (launch tails alone give
  85–95%, e.g. vecadd 28.5); the handoff said "well below".

## Report and evidence (3 Dec)

- `report/simx_workloads.{html,pdf}` built by `scripts/wl_report.py` (data layer `scripts/wl_data.py`).
  New scripts rather than edits to `make_figures.py` / `build_report.py`, so the 2 Dec report stays
  reproducible; `build_report.py` was patched only to keep M-011+ when it rewrites the measurements file.
- PDF via WeasyPrint (Playwright's browser download fails on this node's Node.js); figures embedded as PNG.
- `evidence/evidence_measurements.jsonl`: M-011..M-030 from `scripts/wl_evidence.py`.
- `evidence/evidence_prior_work_4.jsonl`: 112 literature items for 12 thin questions (2 gatherers per topic +
  adversarial re-fetch review; 1 rejected). Review trail: `reviews/evidence_prior_work_4_review.jsonl`.
- `viz/scheduler_evidence_graph.html` rebuilt with `scripts/build_viz.py` (needs networkx); clusters unchanged.

## 3 Dec — study of all 221 questions (Part C)

- `data/question_methods.csv`: per question, primary/secondary method (SIM / SRC / LIT / ARG), experiment
  family, study item, status, cited evidence ids, measurement ids, remaining gap. The method map came from a
  read-only agent (`data/question_methods_draft.csv`); status, answers and gaps from the answer sheets.
- `report/answer_sheets.md`: one evidence-linked answer per question (starred 4.5 and 5.2 first). Writer per
  cluster, adversarial reviewer checking each citation against the evidence text (283 problems flagged in
  total), fixer; every cited id was checked to exist. Result: 18 answered, 199 partial, 4 not answerable here.
  77 questions now cite at least one of our measurements (31 before).
- Not studied by simulation, by construction: energy, power, heat and area (no model in SimX), multi-tenant
  sharing, deadlines and arrival (one resident kernel), scheduling policy (no policy knob), behaviour over time
  (X7 dropped, see above).

## Handoff §5 checklist

- [x] Reproducibility check matches the old rows exactly (4 kernels at 4×4, plus 25 non-default configs).
- [x] `apps.tsv` with 27 passing apps across 8 classes (6 OpenCL); sizes justified here and in `app_sizing_reports.json`.
- [x] Divergence of each "divergent" app checked in counters and disassembly (diverge: 0, if-converted; raycast,
      diverge_loop, diverge_large, uniform_ld, ocl_cfd: real splits).
- [x] Phase 2 complete for every kept app (only the documented fixed-CTA failures); Phase 3 L1 (to 32 warps,
      plus 64-warp probe) and I1 complete; P1 done (cycles identical across perf classes).
- [x] Occupancy checked for every point used in a claim (rule 4 list above; work-limited label in the report).
- [x] Report with per-app panels, per-app table, the classification rule and results, and holds / does not hold
      for each of the four earlier findings (`report/simx_workloads.pdf`).
- [x] CSVs, logs, `apps.tsv`, `NOTES.md`, scripts and report in `BUNDLE/`, zipped (`../handoff_aca_workloads.zip`).
- [x] §6 microarchitecture write-up (`report/microarchitecture.md`) and mechanism links (report section 11).

## 3 Dec — final checks (after the advisor and an adversarial report review)

- **FPU queue for all 27 apps** (X5fq8 at 16×4, 32×4): only ocl_cfd joins the FPU-limited set (1.97×); sgemv
  and diverge are unchanged, so their ~0.6 IPC plateau is not this limit.
- **Memory label corroborated with P4/P7:** the handoff rule (load latency doubles with threads, idle flat) fired
  for 13 apps; with dcache read hit < 60% and ≥ 50 DRAM requests / 1000 cycles at 32×16 required, 8 remain
  (sgemv, arith, jacobi, mstress, uniform_ld, ocl_cfd, ocl_srad, raycast). The other 5 are labelled "load latency
  rises with T (not memory-bound by cache/DRAM counters)".
- **64 warps** run for the latency apps at every added latency; saturation at +400 lands at 64 for vecadd and
  sgemm (reported as "≥64": possibly still rising).
- **mstress multi-core** rows X3c* did 2×/4× work ({PER:N} divides by W×T, not cores); corrected rows X3m*
  have equal instruction counts.
- **Total work** checked with load+store counts across the 18 E1 configs: within 1% for 16 apps; ocl_pathfinder
  varies 1.73× (excluded from F1/F2), uniform_ld 1.15×, ocl_bfs 1.10×, four apps 1.03–1.05×.
- **Report review:** an independent agent checked the report's prose against results.csv and the source. It found
  27 problems: wording too broad for the configs measured, wrong line numbers in citations, a stale build, a
  hard-coded app list, and issue width 2 also replicating fetch slices and ALU/LSU/FPU blocks. All were fixed in
  `scripts/wl_report.py`. Its 17 numeric spot checks all matched.

## 3 Dec (late) — closing the two measurable gaps (user request)

**Behaviour over time (X7), previously dropped.** Fixed the SimX debug build in the environment only: a copy of
conda's glibc 2.17 `<assert.h>` with the modern `_ASSERT_H_DECLS` guard, pre-included for debug compiles
(`setup_node04.sh` step 6b). A debug build gives identical cycles (relu -n4096 4×4: 99,913 both).
`experiments/run_trace.sh` runs SimX at trace level 3 and streams the log through a filter that keeps one line per
issued instruction (cycle, warp, thread mask, unit) — the full log (~2 KB/instruction) never touches disk.
12 kernels at 8 warps × 4 threads; 8 at sweep size (cycles equal the E1 rows exactly), ocl_srad, pathfinder,
dotproduct, raycast at reduced inputs. Trace instruction counts equal PERF counts in all 12.
`scripts/wl_timeline.py` → `experiments/traces/timeline_summary.csv`, per-app window CSVs, `wl_timeline.png`.
Result: mostly one steady phase (windowed IPC CV 0.02–0.13; ramps/tails ≤ 2.2% of cycles; launch boundaries cost
tens of cycles); visible structure in ocl_bfs (IPC/lane steps), ocl_nw (dips per launch), ocl_srad (irregular start),
raycast/ocl_bfs lane drift; median run of consecutive issues by one warp = 1 instruction. Evidence M-031..M-033.

**The sgemv / diverge plateau near IPC 0.6.** One-structure-at-a-time reruns at 16×4 (exps D1, D2*, D3*; D1 equals E1
exactly):
- diverge: only `DISPATCH_QUEUE_SIZE` moves it (8 or 16: 1.33×, IPC 0.62→0.82, idle 38%→18%). Issue skips a warp
  whose unit's dispatch queue has ≥ size−1 credits in use, seen two cycles late (sim/simx/core.cpp:906-911,
  1033-1044). Run for all 27 apps: sort 1.57×, uniform_ld 1.44×, diverge 1.33×, ocl_srad 1.26× (new rule 7,
  "dispatch-queue-limited"); at 32 warps, diverge with a queue of 8/16 aborts with a SimX issue timeout. Evidence M-034.
- sgemv: no single structure moves it (IBUF, dispatch queue, operand collectors, GPR banks, LSU pending, MSHR,
  FPU queue: 0.98–1.01×; DCACHE_WORD_SIZE 4: 0.92×). Issue width 2 gives 1.77× and raises dcache requests from
  0.82 to 1.33 per cycle. At 4 threads the dcache has one bank (sim/simx/constants.h:83-87; VX_config.toml:319),
  and each sgemv load becomes 4 row-strided requests. NUM_LSU_BLOCKS=2 at issue width 1 aborts SimX, so the dcache
  port cannot be isolated from the rest of issue width 2: the conclusion is by elimination. Evidence M-035.

## 3 Dec (night) — environment incident during the bandwidth sweep (X6r)

Installing `libffi readline tcl` into env `vx` (needed by the synthesis tools) made micromamba remove the env's
python 3.11, so `python3` fell back to the system 3.6 while the bandwidth sweep was running. With 3.6,
`ci/gen_config.py` raises a SyntaxError and `tests/regression/common.mk:27` silently replaces CONFIGS.
- 31 of the 75 X6r logs contained the error; no other run in `logs/` or `traces/` was affected (checked).
- All 31 X6r rows and their logs were moved (not deleted) to `results_quarantine_X6r_python36.csv`
  and `logs_quarantine_X6r_python36/`; the sweep was rerun after reinstalling python 3.11 (the reinstall swapped
  tcl/tk 9.0 back to tk 8.6; yosys and OpenSTA still run; vecadd 4×4 again gives 350,980 cycles).
- The driver now marks any run whose log contains the gen_config SyntaxError as `CFGERR`.

## 3 Dec — level-2/3 batch on five RCE nodes; synthesis dropped (limitation)

**Batch.**
- Plans come from `experiments/gen_plans_l2.py` (exp labels L2bE, L2ln*, L2c*, M3r*, L2pz*, G0).
- Each node runs `experiments/run_node.sh` under its own SLURM allocation: node01 44 CPUs, node02 70, node03 62, node04 36, node05 44.
- The Vortex tree, toolchain and envs were copied to every node's local `/scratch/sricharan.v` from one tarball (`/home/sricharan.v/xfer/vx.tar.zst`).
- **Gate:** on every node, vecadd 4×4 gives 350,980 cycles, the same as all earlier runs.

**Compiler variants.**
- `-mllvm -vortex-branch-divergence=0` is not "predication instead of the IPDOM stack". It disables divergence handling: 11 of the first 36 runs failed, and dotproduct hung with "nothing is executing".
- The b and zb variants were stopped and are not used.
- The stack-vs-predication comparison uses Zicond on vs off only (L2pz*), which changes how much the compiler if-converts.

**Edge memory + L2.** Two runs (relu 1×16, arith 4×4) tripped SimX's issue-stall watchdog, which stops a run once one instruction has waited 200,000 cycles. To be rerun with a longer watchdog before being counted as failures.

**Synthesis and power: not done.** Recorded as a limitation, by decision on 3 Dec.
- **Elaboration fails at two configurations.** 16 threads × 8 warps and 32 threads × 4 warps fail before synthesis starts, because the flow's own RAM-folding preprocessing emits `$bits(...)` with hierarchical interface references that the slang front end rejects (`VX_wctl_unit`). Fixing it means patching Vortex's synthesis scripts.
- **The other five configurations were stopped after about 2 minutes, before giving area.** They were 4×4, 8×4, 16×4, 4×8 and 4×16.
- **Power needs more than we have time for.** It needs RTL simulation of a kernel, roughly 1000× slower than SimX. The repo's switching-activity flow is also written for ASAP7, not Nangate45.
- **Decision.** Area and clock alone were judged not worth the time. No perf/mm² or perf/W comes from Vortex itself; level 1 and the energy side of level 2 rest on the literature.
- **Lane-sweep confound.**
  - Vortex derives `FPU_QUEUE_SIZE = 2 × (SIMD_WIDTH / NUM_FPU_LANES)` (VX_config.toml:158). Fewer FPU lanes therefore also raise the FP in-flight limit, the limit already shown to cap ocl_cfd and madmax. In the unpinned runs ocl_cfd and sgemmx got *faster* on fewer lanes.
  - The 16-warp lane sweep was rerun with `FPU_QUEUE_SIZE=2` pinned (exp `L2ln{K}Dq2`, 81 runs on node04).
  - Both are kept: the pinned runs isolate the lanes, and the unpinned runs are Vortex's own design point.
- **Zicond check.**
  - Turning Zicond off changes the cycles of 8 of the 21 regression kernels; the other 13 are identical.
  - Disassembly confirms the `czero` instructions disappear, e.g. diverge 15 → 0 and raycast 8 → 0.
- **Merged batch.**
  - `experiments/results_l2.csv` (953 rows, all PASS) is built by `experiments/merge_l2.py`.
  - The 9 edge+L2 watchdog failures all PASS with `VX_DBG_STALL_TIMEOUT=1000000`.
