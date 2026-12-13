# SIMT Execution and Latency Hiding in the Vortex GPU

**What does an ideal SIMT model look like?** A survey by Adithya J and Sricharan V. It is argued with published studies and measured on [Vortex](https://github.com/vortexgpgpu/vortex), an open-source RISC-V SIMT GPU, using its cycle-approximate simulator SimX.

## The five questions

The questions are asked in order. Each one is answered inside the budget set by the earlier ones.

1. **PPA:** what does a high-performance edge chip get compared with a datacenter chip?
2. **SIMD or SIMT:** how is the SIMT model actually executed, and which organization works best?
3. **iGPU or dGPU:** does shared, slower memory change the design?
4. **General purpose or application specific:** what does ML, graphics or scientific computing want?
5. **Low parallelism:** what happens when the work can't hide the waits?

## Main results

All results come from 27 stock Vortex kernels in 5 workload types and 2,483 simulator runs. Every run passed its own output check.

**Best warps × threads for each combination of choices.** "+x%" means that design is that much faster than the general-purpose design.

| Chip budget | Memory | General purpose | ML | Graphics | Scientific |
|---|---|---|---|---|---|
| Edge (speed) | dGPU | 16×4 | 4×8 (+5.7%) | 16×4 | 4×8 (+1.1%) |
| Datacenter (speed) | dGPU / iGPU† | 16×32 | 16×32 | 16×32 | 16×32 |
| Datacenter (speed per chip size) | dGPU | 16×8 | 8×16 (+4.4%) | 8×16 (+2.1%) | 8×16 (+0.5%) |
| Datacenter (speed per chip size) | iGPU† | 16×4 | 8×16 (+5.6%) | 8×16 (+5.4%) | 8×16 (+2.2%) |

† chosen among the 4 designs measured at low bandwidth. The edge iGPU row was not measured.

- **SIMD or SIMT:**
  - Every vendor, Apple included, runs groups of scalar threads on SIMD lanes; the vendors differ in group width against lanes and in who handles divergence.
  - Fewer lanes than threads: compute-bound kernels lose the full ratio (madmax 8× slower on 4 lanes), while memory-bound kernels barely change (mstress 1.02×).
  - Compiler if-conversion changes 8 of 21 kernels in both directions, with no change on average.
- **iGPU or dGPU:** with 4× less bandwidth, 25 of 27 kernels stay within 6% at 16×4. Bandwidth-bound kernels slow down only at high parallelism, up to 3.8× at 32×16.
- **Application specific:** a domain design is at most 6% faster than general purpose. A design for a single workload type is up to 26% faster (irregular code).
- **Low parallelism:**
  - 13 of 27 kernels are held back by memory waits or a hardware queue, 2 by too little work, 2 by divergence and 1 by cache thrashing.
  - With +400 cycles of memory latency, all five tested kernels need 32 warps.

**Limitations:**
- SimX is cycle-approximate, so ratios between designs are what count.
- No synthesis or power numbers: chip size is a proxy fitted to the Vortex paper's FPGA results.
- Small inputs only.
- The host link is not modelled.
- Vortex has no vector ISA, so the explicit-SIMD side comes from the literature.

## Where things are

Everything is under [`BUNDLE/`](BUNDLE/README.md).

| Path | Contents |
|---|---|
| `BUNDLE/report/slides/` | The deck: `slides.pdf`, `slides_notes.pdf` (notes beside each slide), `speaker_notes.pdf`, LaTeX sources (`body.tex`) and figures |
| `BUNDLE/report/level2_5_results.txt` | Full analysis output: warp width, latency, features, model check, regret, limiters |
| `BUNDLE/report/level2_experiment_plan.md` | What the literature says and the Vortex experiments it points to |
| `BUNDLE/report/simx_workloads.pdf` | Earlier workload-sweep report (warps × threads, latency, issue width, cores, cache) |
| `BUNDLE/report/survey_structure.md` | The five-level structure and how each level is argued |
| `BUNDLE/experiments/results.csv`, `results_l2.csv` | Every run: configuration, status, cycles and counters (plus `.perf.jsonl` with all counters) |
| `BUNDLE/experiments/l2runs/`, `logs/` | Per-run simulator logs |
| `BUNDLE/reviews/level2/` | 207 literature records with screening logs |
| `BUNDLE/scripts/` | `l2_analysis.py`, `slide_figs.py`, `decision_matrix.py`, `merge_l2.py`, report and figure builders |
| `BUNDLE/NOTES.md` | Running log of every run, decision, deviation and incident |
| `questions.md`, `Scheduler Question Graph.html` | The original research-question graph |

## Reproducing

1. **Environment** (Rocky 8, no sudo): `BUNDLE/experiments/setup_node04.sh`, then `source BUNDLE/experiments/env_node04.sh`. Vortex is commit `3fb83fda`, unmodified.
2. **Runs:** `BUNDLE/experiments/run_sweep2.sh <plan> <results.csv> <workers>`.
   - Plans come from `gen_plans.py` and `gen_plans_l2.py`.
   - `run_node.sh` spreads a batch over cluster nodes under SLURM.
   - `merge_l2.py` merges the per-node results.
3. **Analysis and slides:**
   ```
   python BUNDLE/scripts/l2_analysis.py
   python BUNDLE/scripts/slide_figs.py
   cd BUNDLE/report/slides && tectonic slides.tex && tectonic slides_notes.tex && tectonic speaker_notes.tex
   ```

SimX is deterministic: `vecadd` at 4 warps × 4 threads gives 350,980 cycles on every node.
