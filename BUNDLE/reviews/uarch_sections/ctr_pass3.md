## What the performance counters measure

All numbers in this study come from SimX. This is a statement of the study's method, not a fact read from source. Each SimX core keeps one `PerfStats` record, and the CSR unit reads it through `core_->perf_stats()` (sim/simx/core.cpp:1333-1339; sim/simx/csr_unit.cpp:51). The CSR unit maps the fields of that record onto the MPM counter addresses (sim/simx/csr_unit.cpp:133-175). Each call of `vx_device_dump_perf` prints one counter class (sw/runtime/common/perf.cpp:306,364), plus a final instrs/cycles/IPC summary line (perf.cpp:885-886). The class comes from `VORTEX_PROFILING`, which is read once into a static and so is fixed for the process (perf.cpp:41-62,321). Class 1 is the core, class 4 is the dcache and class 7 is memory (VX_types.toml:609,612,615; V072). In the RTL, most counters exist only when `PERF_ENABLE` is set, while `mcycle` and `instret` always exist (hw/rtl/core/VX_scheduler.sv:162-178 always present; VX_scheduler.sv:27-29,329-398 PERF_ENABLE only; V124). Core counters are not cleared when a kernel launches; they count from device reset (sim/simx/core.cpp:511-515). Cache counters behave the same way: bank counters survive on_reset (sim/simx/mem/cache.cpp:880), and the crossbar collision count is cleared only on a device reset, not a launch (cache.cpp:2534-2537). There is one exception, opds, described below. For class 1, perf.cpp prints per-core lines only when there is more than one core (perf.cpp:408). Class 4 prints one dcache line per socket, labelled with the socket's first core, when the dcache is enabled (perf.cpp:565-583). Class 7 always prints a per-core coalescer line (perf.cpp:644), prints per-core lmem/vm lines only when enabled (perf.cpp:630,647), and prints one global memory line (perf.cpp:666).

All runs except the phase-3 X3c2 and X3c4 lines use one core. `VX_CFG_NUM_CORES` defaults to 1 (VX_config.toml:5). blackbox.sh adds `-DVX_CFG_NUM_CORES` when `--cores` is given (ci/blackbox.sh:77), and it also passes through any `CONFIGS` from the environment (ci/blackbox.sh:61). Our sweep driver passes `--cores` only when a plan line sets `cores=` (BUNDLE/experiments/run_sweep2.sh:58). plan_phase3.txt:61-69, written by gen_plans.py:59, sets `cores=1`, `cores=2` and `cores=4`, each with `l2=1`; the X3c2 and X3c4 lines (plan_phase3.txt:64-69) run 2 and 4 cores. With one core, the class-1 totals block is the output we read (perf.cpp:497-541). The totals divide by `tot.cycles`, the sum of cycles over all cores (perf.cpp:462,497-504). So they equal per-core values only when there is one core, which excludes the X3c2 and X3c4 runs.

### Time and throughput

- **cycles.** The counter advances once per core tick, but only while the scheduler is running or an instruction is in flight (core.cpp:527-533). "Running" means a warp is active, a CTA is being fired, or the CTA dispatcher is busy, or, with the raster extension, a forwarded draw is armed (scheduler.cpp:299-305). In the RTL, the counter advances on `busy || kmu_fire` (hw/rtl/core/VX_scheduler.sv:171-173; V073).
- **instrs.** The counter is incremented at commit, once per instruction, on its last packet (`eop`) (core.cpp:1249-1263). When a SIMD split breaks an instruction into packets, only the last packet carries `eop` (dispatcher.cpp:190). A macro-op never reaches commit, but each of its micro-ops does (core.cpp:989-993). Each micro-op trace starts with `eop` true (instr_trace.h:82,99-100; sequencer.cpp:108-109). So a macro-op counts once per micro-op. In the RTL, `instret` adds the number of issue slices that committed in the cycle (VX_scheduler.sv:151-174; V073).
- **IPC.** Per core, IPC is instrs / cycles (perf.cpp:412). The final summary line divides the sum of instrs over all cores by the largest per-core cycle count (perf.cpp:351-362,885-886).

### Scheduler line

- **idle** is sched_idle / cycles (perf.cpp:500).
  - A SimX cycle is idle when no fetch slice has a candidate warp (core.cpp:577-608).
  - A candidate is active, not stalled and inside the slice's mask (scheduler.cpp:203-216).
  - The mask leaves out warps whose in-flight count (instructions scheduled for fetch and not yet staged for issue) has reached IBUF_SIZE (core.cpp:583,602,610,1026-1028). The exception is when every warp's count has reached it and an L1 cache exists (core.cpp:573-576,583).
  - A slice whose fetch latch is full but which has a ready warp keeps the cycle from being idle (core.cpp:588-590).
  - The RTL counts a cycle as idle when no `sched_valid` is set (VX_scheduler.sv:365,377; V067).
- **Denominator mismatch.** sched_idle is evaluated on every core tick, and it goes up on each tick where no slice has a candidate. That check is not gated by the condition that advances cycles (core.cpp:525,531-533,606-608). The Core class defines no `busy()` method, so it ticks on every platform cycle (sim/simx/core.h:38,206; sim/common/simobject.h:22-26,1046,1059-1061). The platform also ticks during cache flushes, host transfers and the launch fence (processor.cpp:268,293,393,410). So idle can include cycles that `cycles` leaves out. How large this effect is in our runs was not determined from source. The RTL has the same mismatch (VX_scheduler.sv:171,377).
- **occupancy** is active_warps / cycles. The percentage then divides by NUM_WARPS (perf.cpp:501-502). Every tick adds the number of active warps (core.cpp:564). A core with no active warp adds zero, because the increment is the popcount of the active-warp mask (core.cpp:564).
- **stalled_warps** is read and summed, but it is never printed (perf.cpp:377,466). Its TOML comment says "total warps stalled at barrier" (VX_types.toml:641). The code adds the popcount of every warp's stalled bit each tick (sim/simx/core.cpp:565; hw/rtl/core/VX_scheduler.sv:359,379; V068).
- **simt_util** is issued_threads / issued_warps. The percentage then divides by NUM_THREADS (perf.cpp:503-504). Both counters are incremented when a warp is picked for fetch. The thread count is taken from the warp's thread mask at that moment (core.cpp:599-604; scheduler.cpp:242). So "issued" here means "selected for fetch", not issued from the ibuffer (core.cpp:593-604). The TOML names these counters "issued warps per cycle sum" and "issued threads per cyclce sum" (VX_types.toml:643-645). The RTL does the same, using `sched_fire` and `sched_tmask` (VX_scheduler.sv:354-361).

### Stall counters

| Counter | SimX increments when | Most per cycle | perf.cpp denominator | RTL |
|---|---|---|---|---|
| fetch | An icache request cannot leave: the pending-tag table is full or the port refuses it (core.cpp:709-711,733-735) | 1 per fetch slice (core.cpp:619-620) | cycles (perf.cpp:510) | icache request valid and not ready (VX_fetch.sv:249,255) |
| ibuf | An icache response is held because its warp's ibuffer is full (core.cpp:647,665-670) | 1 per fetch slice | cycles (perf.cpp:511) | decode valid and not ready (VX_ibuffer.sv:100,106) |
| scrb | At least one warp head in the issue slice waits on a register still in use (core.cpp:875-890,1020-1022) | 1 per issue slice | cycles x ISSUE_WIDTH (perf.cpp:497,512) | also counts a unit that is going full (V069) |
| opds | An operand collector accepts an instruction; it adds (largest number of source registers in one bank) - 1 (opc_unit.cpp:44-62) | not a per-cycle count | cycles x ISSUE_WIDTH (perf.cpp:513) | not determined from source |
| alu, lsu, sfu, fpu | The operand-stage head cannot enter that unit's dispatch queue (core.cpp:811-830) | 1 in total per issue slice | cycles x ISSUE_WIDTH (perf.cpp:514-517) | dispatcher stall per unit type (VX_dispatcher.sv:106) |

- With ISSUE_WIDTH = 1, every denominator equals cycles (perf.cpp:497).
- The stall counters are incremented at different points. fetch and ibuf are counted in fetch_slice(), which fetch() runs once per fetch slice (core.cpp:617-626,665-670,709-711,733-735). scrb and the per-unit dispatch stalls are counted in issue() (core.cpp:811-830,1020-1022). opds is counted in the operand collectors (opc_unit.cpp:60-62). Several can count in the same cycle, so the percentages need not add up to 100% or less.
- SimX counts scrb even in a cycle when another warp issues (core.cpp:888-890,930-943,1020-1022).
- A SimX warp with no register hazard whose target unit is nearly full is skipped and does not add to scrb (core.cpp:891-911). A warp with a hazard counts in scrb whatever the state of its unit, because the scoreboard check comes first (core.cpp:875-890). The RTL folds "going full" into readiness, so RTL scrb does count a warp blocked only by a full unit (VX_scoreboard_table.sv:121-122,174-180; VX_scoreboard.sv:71-77; V069). The TOML comment "data dependency" fits SimX but not the RTL (VX_types.toml:653).
- **opds resets at every launch.** The value is summed from the operand collectors each time it is read (core.cpp:1333-1338). Each collector zeroes its total in `on_reset` (opc_unit.cpp:31-32; operands.cpp:118-120). A launch calls `on_reset` on every unit that is not marked launch-kept (processor.cpp:396-412; simobject.h:1730-1743). The launch-keep scopes cover only the DRAM model, the L3, the L2 and the CP port (processor.cpp:67,119,200; cluster.cpp:84). The core tree is built outside them: clusters at processor.cpp:74-77, sockets at cluster.cpp:64, cores at socket.cpp:328, and Operands at core.cpp:168. So opds restarts at each kernel launch, while the other core counters keep accumulating (core.cpp:511-515). The value is also only 32 bits wide (operands.h:42; opc_unit.h:43-44,71).

### inst_mix, branches, divergence

- **inst_mix.** The per-unit counters are incremented at commit, at the same point as instrs (core.cpp:1251-1263). perf.cpp divides them by instrs (perf.cpp:523-529; V070). The RTL counts them when an `eop` packet is accepted from the operand stage into the dispatcher's per-unit buffer (VX_dispatcher.sv:66-67,97,107).
- **branches.** SimX adds one, on the last packet, for each of these (alu_unit.cpp:396-463):
  - conditional branches;
  - JAL and JALR;
  - SYS instructions (ECALL, EBREAK, xRET, WFI);
  - illegal-instruction traps.

  The TOML comment says "total conditional branches" (VX_types.toml:669). The RTL counts the same op classes as SimX: conditional branches, JAL, JALR, SYS (ECALL/EBREAK/xRET/WFI) and illegal-instruction traps. Decode gives all of them ALU_TYPE_BRANCH, and br_enable counts any such op at eop (hw/rtl/core/VX_decode.sv:243-249,454,467,482,574,1139; hw/rtl/core/VX_alu_int.sv:68,320,361-362; hw/rtl/core/VX_warp_sched.sv:320; hw/rtl/core/VX_scheduler.sv:362,382).
- **divergent.** One count per SPLIT whose then-mask and else-mask are both non-empty (wctl_unit.cpp:104,115,123-131). The RTL counts the same thing (hw/rtl/core/VX_warp_sched.sv:322-324; hw/rtl/core/VX_scheduler.sv:363,383).
- **rate** is divergence / branches (perf.cpp:533). The two counters count different instructions, SPLITs in the warp-control unit and branches in the ALU, so the rate is not a subset fraction (alu_unit.cpp:396-463; wctl_unit.cpp:104-131).

### Memory fields of the class-1 line

- **loads and stores** count the active lanes in each LSU memory request, not instructions (lsu_unit.cpp:787,832-836). Only `LsuType::STORE` counts as a store, so AMOs count as loads (lsu_unit.cpp:661-663). Global and shared-memory addresses both go through this path (lsu_unit.cpp:730-740).
- **load_lat** is load_lt / loads (perf.cpp:539).
  - Each LSU tick adds the number of read lanes still outstanding (lsu_unit.cpp:863-864).
  - When a request is sent, the counter also adds the wait since the cycle after the trace entered the LSU request queue (lsu_unit.cpp:837-842; lsu_unit.h:185-188).
  - Lanes leave the outstanding count when their response is processed (lsu_unit.cpp:467).
  - So load_lat is the mean, per lane, of (response-processing cycle − queue-entry cycle − 1): every cycle from the one after LSU queue entry through the response, except the cycle the request is sent (lsu_unit.cpp:837-842,863-878,467).
- **ifetch_lat** is ifetch_lt / ifetches (perf.cpp:538). ifetches counts the icache requests sent (core.cpp:723-732). Every tick adds the number of outstanding fetches (core.cpp:617-618). A fetch stops being outstanding only when its response moves into decode (core.cpp:671-683). So time a response waits behind a full ibuffer counts as fetch latency.

### Class 4 (dcache) line

- The counts are per socket. The socket sums all of its dcaches, and perf.cpp queries one core per socket (socket.cpp:447; cache_cluster.cpp:83-89; perf.cpp:566-570).
- **reqs** is reads + writes (perf.cpp:579-580). Each counts a request admitted by a cache bank (cache.cpp:1298-1304,1347-1348). This includes requests that join an MSHR chain at admission, whether the chain is waiting for its fill or is draining an ordered write or atomic (cache.cpp:1268-1271,1296-1304). The counts are summed over banks (cache.cpp:3642-3644). How many lanes make up one request was not determined from source.
- **miss_r and miss_w** count bank-pipeline misses and admission-time MSHR joins (cache.cpp:2135-2136,1298-1304). The hit percentage is 1 - misses/accesses (perf.cpp:73-78,580).
- **bank_st** counts crossbar collisions (cache.cpp:3645). With the arbitration tree or a delay, a requesting port counts when a higher port wants the same bank and one of the two is granted (cache.cpp:2715,2723-2744). In the direct-offer mode (cache.cpp:2802), each accepted offer adds the number of other ports that wanted that bank (cache.cpp:2707,2760,2798). The utility figure is reqs / (reqs + bank_st) (perf.cpp:80-82,580).
- MSHR-full stalls are counted and read, but never printed (cache.cpp:1235-1237; perf.cpp:571,578-580).

### Class 7 (memory) line

- Off-chip reads and writes are requests accepted by the DRAM model (memory.cpp:173-177). They are read once, through core 0 (perf.cpp:658-664).
- **lat** is MEM_LT / reads (perf.cpp:665). MEM_LT is the sum, over cycles, of outstanding reads (memory.cpp:88; simobject_lib.h:20-38). A read counts from acceptance until its response is sent (memory.cpp:161,177). With the default Ramulator backend, a read response is ready at cycle_ + 1 + PLATFORM_MEMORY_LATENCY (sim/common/dram_sim.cpp:323,447,452-456); the bank backend does the same (sim/common/dram_bank_model.h:601). So lat includes the latency knob we sweep (BUNDLE/experiments/run_sweep2.sh:50).
- **bank_st** counts collisions in the memory crossbar (memory.cpp:87). Class 7 also prints a per-core coalescer line. It prints per-core lmem and vm lines only when local memory and VM are enabled (perf.cpp:630,641-647).
- Both class 1 and class 7 print a `PERF: memory:` line, but they report different counters (perf.cpp:97-101,540,666).
