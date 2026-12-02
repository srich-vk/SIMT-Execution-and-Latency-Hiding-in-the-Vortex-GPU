## Warp scheduling: how a warp is picked each cycle

This section describes SimX at commit 3fb83fda. RTL differences are noted where they exist.

### Two decisions per cycle

A warp passes two arbitration points. The first is the fetch scheduler. It picks which warp sends its next instruction to the icache (sim/simx/core.cpp:562-615). The second is the issue arbiter. It picks which warp's buffered instruction goes to operand collection (sim/simx/core.cpp:833-1023). Each cycle, SimX runs the core steps in this order: commit, return_dispatch_credits, issue, update_queue_full, decode, fetch, schedule (sim/simx/core.cpp:518-525). update_queue_full sets the unit-full flag that issue reads two cycles later (sim/simx/core.cpp:1032-1044, 906-911).

### Slicing by warp id

Frontend slice `f` owns warps with `wid % FETCH_WIDTH == f` (sim/simx/core.cpp:582). Issue slice `iw` owns warps with `wid % ISSUE_WIDTH == iw`. Its local index `w` is `wid / ISSUE_WIDTH` (sim/simx/core.cpp:840-841). Commit routes each non-FPU unit result (and FPU results when the FPU uses a gather stage) to its issue slice's commit queue by `wid % ISSUE_WIDTH` (sim/simx/core.cpp:1088-1098; sim/simx/fpu_unit.h:24-27). Dispatch credits come back the same way (sim/simx/core.cpp:1051). SimX requires ISSUE_WIDTH to be a power of two. It requires FETCH_WIDTH to be a power of two that divides ISSUE_WIDTH (sim/simx/constants.h:154-159). The RTL takes the issue slice from the low bits of the warp id (hw/rtl/VX_gpu_pkg.sv:770-776) [V023].

The default ISSUE_WIDTH is `pow(2, clog2(up(NUM_WARPS / 16)))` (VX_config.toml:67) [V020]. The config evaluator treats `/` as integer division (ci/gen_config.py:1390-1402). It defines `up(x)` as x, or 1 when x is 0 (ci/gen_config.py:722). Its `clog2` gives 0 for 1 and 1 for 2 (ci/gen_config.py:782-787, 1418-1422). So the default is 1 for 1-31 warps and 2 for 32 warps (VX_config.toml:67; ci/gen_config.py:722,782-787,1390-1402,1418-1422). The design doc says "up to 16 warps has one issue slice" (docs/designs/core_partitioning.md:45), which is narrower than the formula. FETCH_WIDTH defaults to the lowest set bit of ISSUE_WIDTH (VX_config.toml:71) [V021]. In the E1 sweep plans ISSUE_WIDTH is set to 1 (BUNDLE/experiments/gen_plans.py:5,32,46,72; BUNDLE/experiments/run_sweep2.sh:51); the I1 plans use 2 and 4 (BUNDLE/experiments/gen_plans.py:51-53). With ISSUE_WIDTH = 1, FETCH_WIDTH is 1 (VX_config.toml:71). With ISSUE_WIDTH = FETCH_WIDTH = 1, PER_ISSUE_WARPS = PER_FETCH_WARPS = NUM_WARPS (sim/simx/constants.h:147,152). There is then one issue arbiter (sim/simx/core.cpp:113) and one fetch slice (sim/simx/core.cpp:579). At 32 warps (default 2) and at the 64-warp E1 probe (default 4), the pinned value is not the default (VX_config.toml:67; ci/gen_config.py:1390-1402,1418-1422; BUNDLE/experiments/gen_plans.py:72).

### Fetch scheduler

Each cycle, a frontend slice builds a mask of its warps that have fewer than IBUF_SIZE instructions picked but not yet staged for issue. That count includes fetches still in flight. It goes up when the warp is picked (sim/simx/core.cpp:602) and down when the buffer head is staged or issued (sim/simx/core.cpp:856-861, 996-1015, 1026-1030). The flag is `ibuf_inflight_ == IBUF_SIZE` (sim/simx/core.cpp:610). If an L1 cache is enabled and every warp is at that limit, the slice uses all of its warps instead (sim/simx/core.cpp:569-586) [V012]. The RTL applies the same rule (hw/rtl/core/VX_warp_sched.sv:213-225) [V001]. The flag is registered at the end of the previous cycle (sim/simx/core.cpp:609-612). The depth is VX_CFG_IBUF_SIZE, which defaults to 4 (VX_config.toml:64) [V018].

The pick is fixed priority. The slice takes the lowest-index warp that is active, not stalled, and in the mask (sim/simx/scheduler.cpp:207-216) [V012]. The RTL uses a priority encoder for the same pick (hw/rtl/core/VX_warp_sched.sv:227-235) [V001]. A slice whose fetch latch is full does not pick (sim/simx/core.cpp:588-591).

The picked warp is suspended right away (sim/simx/scheduler.cpp:249-250). Suspend and resume write a next-state copy. That copy becomes visible at the end of the cycle, so a released warp can be picked again only on the following cycle (sim/simx/scheduler.cpp:256-261, 307-323).

**Resume rules.** Decode resumes the warp at once unless the instruction is marked warp-stalling (sim/simx/core.cpp:779, 796-798). The RTL does the same with `unlock = ~is_wstall` (hw/rtl/core/VX_decode.sv:1229,1243) [V002]. So a warp has at most one instruction between fetch selection and decode (sim/simx/scheduler.cpp:212,250,311-314; sim/simx/core.cpp:796-798). Loads, stores, AMOs and fences are not marked warp-stalling (sim/simx/decode.cpp:793-875; sim/simx/instr.h:146). The comment at sim/simx/core.cpp:794-795 lists LSU as stalling, but the decoder code does not do that.

| Instruction (SimX decode) | Warp released by |
|---|---|
| BR, JAL, JALR (sim/simx/decode.cpp:769,782,791) | ALU, through branch_ctl. The release is sent when the ALU executes the op and delivered 2 + (result-switch wait) cycles later (sim/simx/alu_unit.cpp:645-652; sim/simx/core.cpp:1063-1067). Fetch sees it the next cycle (sim/simx/scheduler.cpp:256-261). |
| ECALL, EBREAK, URET, SRET, MRET, WFI (sim/simx/decode.cpp:914-923); illegal (sim/simx/decode.cpp:562-566) | Same branch_ctl path as branches. These are BrType ops on the ALU (sim/simx/decode.cpp:563-564,664,921), and the ALU releases any BrType op this way (sim/simx/alu_unit.cpp:650-652). |
| CSR access to mstatus (sim/simx/decode.cpp:895) | SFU, through warp_ctl_out, 1 cycle after the request fires (sim/simx/sfu_unit.cpp:549-554; sim/simx/core.cpp:1068-1077). |
| TMC, SPLIT, JOIN, PRED, WSYNC (sim/simx/decode.cpp:1109-1158) | SFU warp-control result through warp_ctl_out, 1 cycle later, or 2 for JOIN (sim/simx/sfu_unit.cpp:573-577; sim/simx/core.cpp:1068-1077). WSYNC waits in the SFU until the warp's earlier instructions retire (sim/simx/sfu_unit.cpp:528-530). A TMC with a zero mask sends an exit instead, which deactivates the warp (sim/simx/wctl_unit.cpp:88-97; sim/simx/core.cpp:1071-1072). |
| WSPAWN (sim/simx/decode.cpp:1114-1118) | If there is nothing to spawn (n < 2 with one active warp), the warp is released by the SFU warp-control result (sim/simx/scheduler.cpp:351-354; sim/simx/sfu_unit.cpp:573-577). If deferred, the SFU sends no release; the scheduler resumes warp 0 when the spawn applies (sim/simx/wctl_unit.cpp:99-103; sim/simx/scheduler.cpp:183-200, 351-359). |
| BAR sync; BAR wait with rd = 0 (sim/simx/decode.cpp:1132-1154) | Barrier unit release (sim/simx/barrier_unit.cpp:54-56; sim/simx/core.cpp:1078-1082). See Barriers for the paths, including a BAR wait whose phase has passed, which is released without waiting for other arrivals, after kOpApplyLag+1 cycles (2, or 3 with more than one SFU block) (sim/simx/barrier_unit.cpp:30, 54-56, 135-137). |
| Stalling macro-ops: OM and RTU extensions only (sim/simx/decode.cpp:1298,1319-1321,1325,1362-1364,1375-1377,1385,1404-1405) | Issue of the last micro-op (sim/simx/core.cpp:984-988). The base-ISA AMO macro-op is not warp-stalling (sim/simx/decode.cpp:862-864). |
| RTU WAIT, RTU builds only; warp-stalling but not a macro-op (sim/simx/decode.cpp:1406-1420) | Not determined from source. |

Decode sets `resume_warp` on every warp-stalling instruction (sim/simx/core.cpp:779-784). If it is still set when the last (eop) result leaves the functional unit into the commit queue, the warp is released at that point (sim/simx/core.cpp:1106-1113). For the base-ISA rows above, the ALU or the SFU clears it first (sim/simx/alu_unit.cpp:650-652; sim/simx/sfu_unit.cpp:551-553,573-578). Which extension instructions use this release is not determined from source.

The RTL marks the same branch and EXT1 groups as warp-stalling (hw/rtl/core/VX_decode.sv:461,474,489,813,855) [V003].

If every active warp stays stalled for the timeout, a watchdog aborts the simulation (sim/simx/scheduler.cpp:269-297). The watchdog is armed only once a CTA warp has been dispatched (sim/simx/scheduler.cpp:275-277).

### Issue arbiter

Each issue slice has one arbiter over its PER_ISSUE_WARPS warps. It is GreedyMatrix when there are more than 8 warps per slice, and GreedyRR otherwise (sim/simx/core.cpp:113) [V011]. With ISSUE_WIDTH = 1, as in the E1 sweep plans (BUNDLE/experiments/gen_plans.py:32,72), this means GreedyRR for 1-8 warps and GreedyMatrix for 9-32 warps in the phase2 E1 grid, and also GreedyMatrix at 64 warps in the E1 probe line (BUNDLE/experiments/gen_plans.py:72; sim/simx/core.cpp:113; sim/simx/constants.h:147).

"Greedy" means the arbiter keeps granting the last winner as long as it still requests (sim/common/simobject_lib.h:85-88, 92-94). When the winner stops requesting:
- GreedyRR moves to the next requester after the last winner (sim/common/simobject_lib.h:89).
- GreedyMatrix picks the least recently granted requester (sim/common/simobject_lib.h:57-58, 95-99, 131-139).

From reset, GreedyRR has no last winner, so its first pick rotates from index 0 (sim/common/simobject_lib.h:72,89). The matrix order starts with the highest index first (sim/common/simobject_lib.h:73-75). The arbiter state changes only when the issue is accepted (sim/simx/core.cpp:929-943; sim/common/simobject_lib.h:117-118). The RTL uses a sticky ("Greedy") arbiter: matrix above 8 warps, round-robin otherwise (hw/rtl/core/VX_scoreboard.sv:190-194; hw/rtl/libs/VX_generic_arbiter.sv:67-71; hw/rtl/libs/VX_rr_arbiter.sv:461-465; hw/rtl/libs/VX_matrix_arbiter.sv:57) [V008].

**What makes a warp ready at issue.** All of the following must hold (sim/simx/core.cpp:843-926):
- Its instruction buffer is not empty.
- The scoreboard shows no pending write to its source registers or to the fcsr/trap-CSR bits it reads or writes (sim/simx/scoreboard.cpp:60-62, 69-75). The destination register is checked only for instructions that write back (sim/simx/scoreboard.cpp:63-68); writes to x0 do not count as write-back (sim/simx/core.cpp:777-778).
- Its micro-op sequencer is not still starting.
- No other warp in the slice holds the issue lock (sim/simx/core.cpp:896-901, 965-975).
- It did not, in the previous cycle, issue a yielding micro-op while another warp also requested with one. Such a warp is masked for one cycle (sim/simx/core.cpp:838-839, 902-904, 976-980).
- The target unit's dispatch queue is not near full. This is tested at DISPATCH_QUEUE_SIZE-1 credits, as seen two cycles back (sim/simx/core.cpp:906-911, 1037). The credits also count ops still in operand collection (sim/simx/core.cpp:906-908, 952). The RTL has the same going-full credit check: a per-unit pending counter of DISPATCH_QSIZE whose almost-full flag (at SIZE-1) clears the warp's operands_ready (hw/rtl/core/VX_scoreboard.sv:38-60; hw/rtl/libs/VX_pending_size.sv:21; hw/rtl/core/VX_scoreboard_table.sv:174-177) [V014].
- In RTU builds only, a TRACE macro must reserve a ray-pool slot (sim/simx/core.cpp:912-921).

The slice issues only if its operand-collector input has room (sim/simx/core.cpp:171-172, 930). SimX adds one to scrb_stalls per slice per cycle when at least one warp's instruction or micro-op hits the scoreboard, on registers or fcsr/trap-CSR bits (sim/simx/core.cpp:875-890, 1020-1022). That test comes before the sequencer, issue-lock, yield and unit-full checks, so a warp blocked only by those does not count (sim/simx/core.cpp:875-911). In the RTL, STALL_SCRB also counts a warp that is not ready because its target unit is going full (hw/rtl/core/VX_scoreboard.sv:71-77; hw/rtl/core/VX_scoreboard_table.sv:174-180; hw/rtl/core/VX_issue_slice.sv:60; hw/rtl/core/VX_csr_mpm.sv:75) [V069]. So scrb_stalls does not mean the same thing in SimX and RTL.

### Warp creation and termination

**KMU.** The KMU sends at most one CTA per cycle. It sends to the next ready core lane, round-robin from a pointer, except that a locked cluster's remaining CTAs stay with its owning core and do not advance the pointer (sim/simx/kmu/kmu.cpp:137-184, 148-151, 181-184).

**CTA dispatcher.** A CTA alone in its cluster is admitted to the lowest free slot (sim/simx/cta_dispatcher.cpp:161-168). The number of usable slots is NUM_WARPS when the CTA uses no LMEM. Otherwise it is min(NUM_WARPS, LMEM capacity / stride), with at least 1 (sim/simx/cta_dispatcher.cpp:29-30, 91-113, 152; sw/common/lmem_slot.h:37-39). A CTA needs ceil(block_size / NUM_THREADS) warps (sim/simx/cta_dispatcher.cpp:29, 219). The dispatcher waits one cycle after accepting a CTA (sim/simx/cta_dispatcher.cpp:238, 256-259). It waits FETCH_WIDTH more cycles when FETCH_WIDTH > 1 and the CTA shape changed (sim/simx/cta_dispatcher.cpp:240-253). Then each launch lane, one per fetch slice, launches its lowest free warp each cycle (sim/simx/cta_dispatcher.cpp:261-296). The scheduler activates that warp the next cycle, holds it stalled for that cycle, and lets it be picked the cycle after (sim/simx/scheduler.cpp:167-175).

**WSPAWN.** In SimX, the spawn count is n = min(rs1, NUM_WARPS) (sim/simx/wctl_unit.cpp:101; sim/simx/scheduler.cpp:352). The spawn is deferred unless n < 2 with one active warp (sim/simx/scheduler.cpp:353-359). A deferred spawn applies once only one warp is active. It then activates warps 1 to n-1 at the given PC, sets thread 0 in each spawned warp's mask, gives each warp 0's mscratch, and resumes warp 0 (sim/simx/scheduler.cpp:183-200). Whether the other mask bits of a spawned warp are clear is not determined from these lines (sim/simx/scheduler.cpp:190). The RTL instead activates every warp below rs1 except the issuing warp (hw/rtl/core/VX_wctl_unit.sv:170-173) [V039]. The RTL also waits until one warp remains (hw/rtl/core/VX_warp_shared_unit.sv:46,199,206).

**TMC and PRED.** A TMC with a zero mask exits the warp (sim/simx/wctl_unit.cpp:88-97; sim/simx/core.cpp:1071-1072). Any empty mask deactivates the warp and notifies the CTA dispatcher (sim/simx/scheduler.cpp:329-347). A PRED that leaves no active lanes falls back to the rs2 mask (sim/simx/wctl_unit.cpp:49, 192-195). The RTL deactivates on a zero TMC mask in the same way (hw/rtl/core/VX_warp_sched_ctx.sv:194-198) [V040]. Each exiting warp's retirement lands 3 cycles later and decrements its slot's warp count (sim/simx/cta_dispatcher.cpp:301-308, 120-130). The slot is free when that count reaches zero, and no CTA is admitted in a cycle where a retirement lands (sim/simx/cta_dispatcher.cpp:120-143).

### Barriers

Every BAR form (sync, arrive, wait) waits in the SFU until the LSU is drained (sim/simx/sfu_unit.cpp:483-489, 531-533; sim/simx/core.cpp:1305-1307). The RTL also requires the MMU to be empty (hw/rtl/core/VX_wctl_unit.sv:187) [V062].

The barrier count comes from rs2 (sim/simx/wctl_unit.cpp:160-181). A local barrier releases all waiting warps when the arrival count reaches that count and no transaction events are pending (sim/simx/barrier_unit.cpp:96-113). If events were still pending, the release happens when the last event finishes (sim/simx/barrier_unit.cpp:162-190). A BAR wait whose phase has already passed is released without waiting for other arrivals, after kOpApplyLag+1 cycles (2, or 3 with more than one SFU block) (sim/simx/barrier_unit.cpp:30, 54-56, 123-138).

For a global barrier, each core waits until all its active warps have arrived and no events are pending. It then sends one arrival to the global barrier (sim/simx/barrier_unit.cpp:79-95). Waiting warps are released by global_resume (sim/simx/barrier_unit.cpp:140-154). The cross-core wait itself is not described by these lines.

### Configurability

The fetch policy is fixed lowest-index priority (sim/simx/scheduler.cpp:211-215). The issue arbiter type is fixed by PER_ISSUE_WARPS (sim/simx/core.cpp:113). No VX_CFG key selects either policy; a whole-file search of VX_config.toml finds only cache REPL_POLICY keys [V104]. Related size knobs include NUM_WARPS, ISSUE_WIDTH, FETCH_WIDTH, IBUF_SIZE and DISPATCH_QUEUE_SIZE (VX_config.toml:59-71), and NUM_OPCS (VX_config.toml:77), the number of operand collectors per issue slice that take instructions from the slice's operand-collector input port (sim/simx/operands.cpp:94-97, 145-150). Issue is gated by the room in that input port (sim/simx/core.cpp:171-172, 930). The stall-watchdog timeout comes from EXT_SCHED_STALL_TIMEOUT or VX_DBG_STALL_TIMEOUT (sim/simx/scheduler.cpp:269-274).

**Related counters.** Each cycle, SimX adds the counts of active and stalled warps (sim/simx/core.cpp:564-565) [V068]. It counts an idle cycle when no slice has a fetch candidate (sim/simx/core.cpp:577-608). ibuf_stalls goes up by one per frontend slice on each cycle that the slice's head icache response waits at the icache output because its warp's buffer queue was full last cycle (ibuf_queued_ >= IBUF_SIZE); with EXT_C it counts only when the decompressor emits (sim/simx/core.cpp:611, 617-622, 638-639, 647, 650-652, 665-670).
