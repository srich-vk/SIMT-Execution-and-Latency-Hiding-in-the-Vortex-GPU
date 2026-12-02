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
