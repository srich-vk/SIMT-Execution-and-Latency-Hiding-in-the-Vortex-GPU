# Brief for level-2 literature gatherers (SIMD vs SIMT)

Read the protocol first: `/home/sricharan.v/warpscope/BUNDLE/report/lit_protocol_level2.md`. This brief adds the output format and the Vortex facts you need for the "Vortex test" fields.

## Rules (from the project owners)

1. **Retrieved sources only.** Every record must come from a page or PDF you retrieved in this session with WebFetch; use WebSearch to find candidates. Never cite from memory. If you could read only the abstract, set `access` to `"abstract"` and give no numbers from it.
2. **Facts, not conclusions.**
   - Copy numbers exactly, with their locator (section, table or figure).
   - Short verbatim quotes are welcome.
   - The `claim` field states the *paper's* conclusion, not yours.
3. **One record per comparison.** A paper that reports several comparisons gives several records.
4. **Quality over quantity.** About 10–20 strong records per gatherer.

## Output

Write two files; the file names are given in your task.

### `raw_<block>_<angle>.jsonl`

One JSON object per line, with these keys:

| Key | Content |
|---|---|
| `block`, `angle` | as given in your task |
| `work` | authors; title; venue; year |
| `url` | the URL you retrieved |
| `access` | `"full"`, `"abstract"` or `"secondary"` |
| `source_type` | `"study"`, `"vendor_doc"`, `"dissection"` or `"reverse_engineering"` |
| `class` | `"GPU-class"`, `"CPU-class"` or `"existing GPU"` |
| `compared` | the organizations or mechanisms compared |
| `held_equal` | what the study keeps the same |
| `platform` | silicon, RTL/FPGA, or simulator (which) |
| `process_clock` | process node and clock |
| `memory_matched` | true, false or "unknown" |
| `workloads` | list of objects: `{"name": ..., "type": "A".."G" or "?"}`. Types: A dense regular, B bandwidth streaming, C latency-bound irregular, D divergent, E sync-heavy, F small/low parallelism, G capacity-bound. |
| `metrics` | metric names as the paper defines them |
| `results` | list of `{"value": "exact text", "locator": "Table 3"}` |
| `envelope` | edge/embedded, datacenter or unspecified, plus scale |
| `limitations` | the authors' own stated limitations |
| `claim` | the paper's conclusion in one sentence, with its conditions |
| `varied` | the independent variables |
| `held_fixed` | the controlled variables |
| `vortex_test` | how this claim could be re-tested on Vortex, in concrete terms |
| `vortex_files` | the Vortex knobs or files involved |
| `feasibility` | `"direct"`, `"needs new kernel"`, `"needs RTL change (out of project scope)"` or `"not possible"`, with the reason |
| `expected_observable` | which Vortex counters or metrics would show the effect, and in which direction |
| `grade` | object with `node_matched`, `mem_matched`, `same_workloads`, `metric_comparable`, `energy_source` ("model", "measured" or "none"), `strong_baseline`, `evidence_level` ("silicon", "rtl_fpga", "simulator" or "analytical") |

### `raw_<block>_<angle>_screening.csv`

Columns: `title,url,stage,decision,reason`. Include every candidate you looked at, including rejected ones.

## Vortex facts

These were checked in the Vortex source at commit 3fb83fda. Use only these when you fill `vortex_test` and `feasibility`.

**Execution model**
- Vortex is SIMT on SIMD lanes. `NUM_THREADS` is the warp size (at most 32 on RV32). `NUM_WARPS` can go up to 64 in SimX.
- **Physical lanes** can be narrower than the warp. `NUM_ALU_LANES`, `NUM_FPU_LANES`, `NUM_LSU_LANES` and `NUM_SFU_LANES` default to the warp size; if set lower, a warp instruction executes in NUM_THREADS/lanes passes (`sim/simx/alu_unit.cpp:289-294`). This makes spatial vs temporal SIMD testable directly.
- **`ISSUE_WIDTH`** gives N issue slices. It also replicates the fetch slices and the ALU, LSU and FPU blocks (`VX_config.toml:71,125,133,157`).
- **Divergence** uses a per-warp IPDOM reconvergence stack (split/join, `sim/simx/wctl_unit.cpp:104-158`). There is no per-thread PC, so independent thread scheduling would need an RTL change.
- **Compiler if-conversion** uses Zicond, enabled in `tests/regression/common.mk:70`. A switch `-mllvm -vortex-branch-divergence=0` is present but commented out at line 73. Both can be varied through a compiler wrapper, without touching Vortex. So "stack vs predication" is testable.
- **Warp scheduling:**
  - Fetch picks the lowest-index ready warp each cycle.
  - The issue arbiter is GreedyRR up to 8 warps per slice and GreedyMatrix above that (`sim/simx/core.cpp:113`).
  - The policy cannot be selected, so a policy change needs an RTL change.
- **Registers:** fixed at 32 integer + 32 FP registers per thread (`sim/simx/constants.h:71`). There is no per-kernel register allocation.
- **Uniform values:** there is no scalar datapath. There is only a compiler annotation `__UNIFORM__` and a vote intrinsic (`sw/kernel/include/vx_intrinsics.h:25,395`).
- **Prefetcher:** none.
- **Vector ISA:** there is no RISC-V V on the current master; it exists only on old archived branches.

**Other knobs available through CONFIGS (no source change)**
- `IBUF_SIZE`
- `DISPATCH_QUEUE_SIZE`
- `FPU_QUEUE_SIZE` (default 2: FP results in flight)
- `NUM_OPCS`
- `NUM_GPR_BANKS`
- `LSU_PENDING_LIMIT`
- `DCACHE_SIZE`, `DCACHE_MSHR_SIZE`, `DCACHE_WORD_SIZE`
- L2/L3 enable
- `PLATFORM_MEMORY_TYPE` (HBM2, HBM3, GDDR6), `PLATFORM_MEMORY_DATA_RATE`, `PLATFORM_MEMORY_NUM_BANKS`, `PLATFORM_MEMORY_LATENCY`
- cores and clusters
- `LMEM_SIZE` (shared memory)
- extensions: atomics (EXT_A), FP16 (ZFHMIN), FP64 (64-bit build), virtual memory, DMA, tensor/texture/raster/ray-tracing units

**Measurement flows**
- SimX, a cycle-approximate simulator, with counters:
  - cycles, instructions, IPC;
  - scheduler idle, occupancy;
  - active lanes per instruction (simt_util);
  - stalls by cause;
  - branches and divergent branches;
  - load latency;
  - dcache and DRAM counters.
- Per-instruction issue traces.
- Verilator RTL simulation.
- Yosys + OpenSTA synthesis on the Nangate 45 nm library (area, timing), and power from switching activity (SAIF) (`hw/syn/yosys`).
- New kernels can be added under `tests/regression/`.

**Workloads already characterized:** 27 kernels across types A–F, with warp × thread sweeps, latency, issue width, cache size and diagnosis runs (`/home/sricharan.v/warpscope/BUNDLE/report/simx_workloads.html`).

**Project rule:** Vortex itself is not modified. Anything needing an RTL change is out of scope, but should still be recorded with that feasibility.
