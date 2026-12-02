# SIMT hardware survey handoff (pasted by Adithya into the chat, kept verbatim for context)

Note: paths below are on Adithya's laptop and are not included in this bundle.

---

Handoff — SIMT hardware survey (ACA course project)

Scope
High-quality survey only. Fixed: SIMT programming model (scalar per-thread code, warps, masks). Surveyed: hardware that executes it (SIMD lanes vs alternatives), with Vortex 3.0 as reference platform. No novel proposal, no A* paper, no implementation.
Dropped: A* novel-mechanism attempt. Two-agent review (4 rounds) killed "hardware-inferred loop/affine capture": CF/DA (arXiv 2512.00032) already does it on Vortex. Don't retry.

Inputs
* Original dossier: /home/adi/Downloads/vortex3_simt_simd_research.pdf. Errata: v3.0 synth is sv2v→Yosys→ABC→OpenSTA (CIRCT/`read_slang` only on master, `CHANGELOG.md:65,166`); MICRO'21 PDF link dead, use DOI 10.1145/3466752.3480128.
* Raw review output + all prior-art records: `~/.claude/projects/-home-adi-Projects-M26-ACA-ACA-course-project/f71d8858-00de-4b17-807a-0e537b381768/subagents/workflows/wf_776016ee-ac2/journal.jsonl`

Vortex 3.0 facts (verified in source, commit `7fe19369587c`)
* Default 1 core, 4 warps, 4 threads, issue width 1 (`VX_config.toml`). 32 int + 32 FP regs/thread, one banked GPR file (`hw/rtl/VX_gpu_pkg.sv:42,53,55`). IPDOM stack hw/rtl/core/VX_ipdom_stack.sv.
* No RVV in v3.0. Vector code only on `archive/simx-vector` (2022), `archive/simx-vpu`, `archive/rtl-vector` (Feb 2025).
* Perf counters `VX_types.toml:606-747` (issued threads, stalls by cause, divergence, MSHR, coalescer, mem latency); `ci/blackbox.sh --perf=N`.
* Compiler VOLT (LLVM 20.1.8, SIMT only, no RVV), arXiv 2511.13751.

Survey skeleton
1. Programming model vs hardware; why SIMT model persists (precedents, unverified: Larrabee/Xeon Phi, Cell failed; AMD/Intel/ISPC keep SIMT over SIMD hw; industry shift is to tile-level ops, not explicit vectors).
2. Taxonomy of SIMT backends (below), per class: mechanism, results, platform/baseline, pros/cons.
3. Head-to-head SIMD-vs-SIMT design-space studies.
4. Comparison pitfalls: IPC not comparable across models (use useful ops/s); report cycles and time separately (Ara2: ~half of >3× is clock); stock Vortex is weak baseline; tiny default config doesn't scale; match memory system; TCU/DXA same on both sides; device vs end-to-end time; energy needs power model (Yosys = area); per-kernel + Pareto, not geomean only. "Edge vs cloud" = parallelism, regularity, arithmetic intensity, latency-vs-throughput goal, area/power cap.
5. Vortex ecosystem and open problems.

Sources by class
Legend: ✓ full text opened, A abstract/metadata only, S search snippet only, M from memory. Opened by workflow subagents unless noted; numbers as reported by the papers.
1. Spatial SIMD lanes + IPDOM stack — Vortex MICRO'21 (DOI above), v3.0 repo ✓.
2. Scalarization / uniform-affine execution
* SIMTight ICCD'24 ✓ https://www.cl.cam.ac.uk/~tmj32/papers/docs/naylor24-iccd.pdf — runtime uniform/affine detect, no ISA change; 68% RF storage cut, 20% exec-time cut, +7% logic; scalar pipe has no loads/stores; not Vortex.
* Collange et al. Euro-Par'09 wksp A https://hgpu.org/?p=3640 — up to 34% RF reads, 22% computations uniform/affine.
* Kim et al. ISCA'13 ✓ https://www.csl.cornell.edu/~ji/papers/kim-vstruct-isca2013.pdf — hw affine exec incl. memory; 4-17% (GP-SIMT), 20-65% (FG-SIMT).
* Xiang et al. ICS'13 ✓ https://hzhou.wordpress.ncsu.edu/files/2022/12/ics13.pdf — 12.0% perf, 12.6% energy.
* Convergence & Scalarization CGO'13 A https://research.nvidia.com/publication/2013-02_convergence-and-scalarization-data-parallel-architectures — compiler; 29% fewer dispatched instrs.
* G-Scalar HPCA'17 S https://ideals.illinois.edu/items/112091/bitstreams/367102/data.pdf
* Affine register files TODAES'17 A https://doi.org/10.1145/3133218 — 5.18% GPU energy.
* DARSIE ASPLOS'20 ✓ https://engineering.purdue.edu/tgrogers/papers/yeh.asplos2020.pdf — 23% fewer instrs, 30% perf, 25% energy.
* R2D2 ISCA'23 A https://doi.org/10.1145/3579371.3589039 — 28% fewer instrs, 1.25×, 17% energy.
* DAC ISCA'17 ✓ https://www.cs.utexas.edu/users/lin/papers/isca17.pdf — compiler splits affine warp; enq/deq run-ahead.
* Industry: NVIDIA Turing uniform datapath ✓ https://arxiv.org/pdf/1903.07486 ; AMD SALU ✓ https://rocm.docs.amd.com/projects/HIP/en/latest/understand/hardware_implementation.html ; NVIDIA US9830156B2 ✓ ; Samsung US10061591B2 ✓ ; WIR HPCA'18 S.
3. Temporal / spatiotemporal SIMT — STSIMT TACO'15 ✓ https://doi.org/10.1145/2811402 — +19.6% perf, 26.2% EDP (GPGPU-Sim).
4. Vector-register backend
* Ventus ICCD'24/TVLSI'25 ✓ https://github.com/THU-DSP-LAB/ventus-gpgpu — zve32f + custom; 83.9% fewer instrs, 87.4% lower CPI vs Vortex (custom CPI metric, workloads not public).
* VESICA ICCAD'26 — exists (program pp.97-98); contents not public. https://blaisetine.github.io/publications/iccad-26-vesica/
* RVV for Vulkan on Vortex ISPASS'25 poster A https://doi.org/10.1109/ISPASS64960.2025.00053 — 54% fewer cycles (number only on Vortex project site).
5. CGRA / dataflow — DICE ISCA'26 ✓ https://arxiv.org/abs/2605.05496 — 1.77-1.90× dynamic energy eff., ~1.04-1.05× perf. CPU-side: DynaSpAM ISCA'15 ✓, VEAL ISCA'08 ✓, MESA ISCA'23 S.
6. Decoupled access/execute, streams, latency hiding
* CF/DA arXiv 2512.00032 ✓ (also checked by me) https://arxiv.org/abs/2512.00032 — on Vortex, CSR-configured hw loops + loop predication stack + streaming lanes; 8× avg, 10× max; Table III 1 core 0.87→4.63 GFLOP/s, 2.41→2.89 mm²; unroll-8 only 0.90.
* WASP HPCA'24 ✓ https://www.nealcrago.com/wp-content/uploads/WASP_HPCA2024_preprint.pdf ; Exposing Memory Access Patterns TACO'18 A (33% fewer instrs, 26% runtime).
* Streams (non-GPU): SSR IEEE TC 70(2) ✓ https://arxiv.org/abs/1911.08356 (2-5×, 11% area, LLVM auto-mapping); Snitch FREP ✓ https://arxiv.org/abs/2002.10143 ; SSP ISCA'19 ✓ (1.37×); Stream Floating HPCA'21 S; Near-Stream HPCA'22 ✓; Schnizo arXiv 2611.01904 ✓ (4.4×, +156% area).
* Prefetch/runahead: MTA MICRO'10 ✓; APOGEE PACT'13 S; CAPS IPDPS'18 ✓ (8% avg); Warped-Preexecution HPCA'16 S; DVR MICRO'23 ✓; SVR MICRO'24 ✓.
7. Divergence hardware
* Branch-mask on Vortex SimX, Electronics 15(1) 2026 A https://doi.org/10.3390/electronics15010125 — 31% avg / 40% max branch-cycle cut (full text 403).
* DWS ISCA'10 ✓ https://www.cs.virginia.edu/~skadron/Papers/meng_dws_isca10.pdf — 1.7×, <1% area.
* VWS ISCA'15 ✓ https://www.cs.utexas.edu/users/skeckler/pubs/ISCA_2015_VWS.pdf — +35% divergent, ~5% area; 4-wide warps raise front-end pressure.
* DWF (Fung MICRO'07) M; Loop Aware Scheduler COMPAS'21 S; RISC-V SIMT+scalar core coupling (Springer 2025) S.
8. Independent thread scheduling (Volta) — M, find source.
9. SIMT on CPU SIMD/MIMD — CuPBoP (used by VOLT front end) checked; ISPC M.

Head-to-head SIMD vs SIMT studies (core of survey)
* Maven ISCA'11 A https://hgpu.org/?p=5478 — MIMD / vector-SIMD / subword-SIMD / SIMT / vector-thread VLSI study.
* Threads or Vectors? CF'26 ✓ https://pulp-platform.org/docs/cf2026/Amirhossein_Kiamarzi_CF26r.pdf — PULP SPMD cluster vs Spatz vector.
* Ara2 IEEE TC'24 ✓ https://arxiv.org/abs/2311.07493 — 8×2-lane >3× vs 1×16-lane, ~1.5× per cycle. AraXL ✓ https://arxiv.org/abs/2501.10301 . e-GPU ✓ https://arxiv.org/abs/2505.08421 (Vortex-based TinyAI).

CPU loop mechanisms (related work only) — Revolver HPCA'14 ✓, Intel US9904549B2 ✓, Dynamic Vectorization ISCA'99 A, Speculative DV ISCA'02 ✓, Constable ISCA'24 ✓, RENO ISCA'05 ✓, Continuous Optimization ISCA'05 ✓, XLOOPS MICRO'14 ✓, AMD US6003128 ✓. URLs in journal.

Open items
* Verify all M and S entries before citing; get full text for G-Scalar, R2D2, branch-mask.
* VESICA contents: recheck when published.
* Cross-platform numbers are not comparable (different sims, baselines, metrics) — survey must say so per row.
