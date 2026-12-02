## Dependency tracking: the scoreboard

This section describes how SimX stops an instruction from issuing before its operands are ready, and how the RTL compares. Everything below refers to Vortex commit 3fb83fd.

### State: per-warp, per-register in-use bits

SimX keeps one `Scoreboard` object per core. The core creates it when it is built (sim/simx/core.cpp:155-157). For each warp, the scoreboard holds one bitset per register type (sim/simx/scoreboard.cpp:19-27). The register types are None, Integer and Float (sim/simx/types.h:162-167). Each bitset is `RegMask`, a `std::bitset<MAX_NUM_REGS>` with MAX_NUM_REGS = 32 (sim/simx/types.h:94; sim/simx/constants.h:71). So each warp has 32 integer and 32 floating-point in-use bits. Each warp also has a small mask for CSR fields (sim/simx/scoreboard.h:85; sim/simx/scoreboard.cpp:22). Its bits are FCSR_FFLAGS, FCSR_FRM and TRAP_CSRS (sim/simx/instr.h:238-246). An owner map records which trace reserved each register (sim/simx/scoreboard.h:87; sim/simx/scoreboard.cpp:106). The map is read only by `get_uses`, for the timeout and debug messages (sim/simx/core.cpp:552,878; sim/simx/scoreboard.cpp:85,93), and by the assertions in `reserve` and `release` (sim/simx/scoreboard.cpp:105,113). It has no effect on issue timing. Issue is decided by `in_use`, which does not read the map (sim/simx/scoreboard.cpp:58-77).

The RTL keeps equivalent per-warp state, but organizes it differently. SimX has one `Scoreboard` per core covering all warps (sim/simx/core.cpp:155-157; sim/simx/scoreboard.cpp:19-27). The RTL has one `VX_scoreboard` per issue slice (hw/rtl/core/VX_issue_slice.sv:54). Inside it there is one `VX_scoreboard_table` per warp of that slice (hw/rtl/core/VX_scoreboard.sv:99-124). Each table holds `inuse_regs[NUM_REGS]` plus `inuse_xregs[NUM_XREGS]` (hw/rtl/core/VX_scoreboard_table.sv:67-68). NUM_REGS is REG_TYPES × 32, where REG_TYPES is 1 plus the F-extension flag. NUM_XREGS is 3 (hw/rtl/VX_gpu_pkg.sv:111,122,124,130-138). So the RTL has float in-use bits only when F is enabled, while SimX always allocates a mask for every register type (hw/rtl/VX_gpu_pkg.sv:122; sim/simx/scoreboard.cpp:23-25). This restates V013.

### Checks: RAW and WAW, and no WAR check

When SimX checks whether an instruction may issue, it tests three things (sim/simx/scoreboard.cpp:58-77):
- any CSR field the instruction reads or writes;
- the destination register, if the instruction writes one (WAW);
- each of up to three source registers (RAW), with NUM_SRC_REGS = 3 (sim/simx/constants.h:73).

If any of these bits is set, the warp is kept out of the ready set and the instruction does not issue (sim/simx/core.cpp:875-890,922). At decode, a write to integer x0 does not set `wb`, so a decoded instruction never reserves x0 (sim/simx/core.cpp:774-778). Micro-op traces set `wb` from the destination type alone, without that filter (sim/simx/sequencer.cpp:122). Whether any micro-op names x0 as its destination is not determined from source. The WAW test in `in_use` keeps a second writer of a busy destination from issuing (sim/simx/scoreboard.cpp:63-67). `reserve` also asserts that no owner is recorded for the register (sim/simx/scoreboard.cpp:105).

The scoreboard does not track readers, so it has no WAR check (sim/simx/scoreboard.cpp:101-107). SimX copies source values from the register file at issue (sim/simx/core.cpp:945; sim/simx/operands.cpp:195-210; sim/simx/opc_unit.cpp:69-93).

The RTL checks rd, rs1, rs2 and rs3 against `inuse_regs`, ignoring a register released in the same cycle (hw/rtl/core/VX_scoreboard_table.sv:76-77,143-146). It checks the read|write xreg masks against `wb_inuse_xregs`, which is `inuse_xregs` minus the xregs released this cycle (hw/rtl/core/VX_scoreboard_table.sv:83-84,99-108,150-151). This restates V013.

### When a register is reserved and released

**Reserve.** In SimX, the reservation happens in the same cycle the instruction leaves for the operand stage. At that point the destination bit and any written CSR fields are set (sim/simx/core.cpp:942-964; sim/simx/scoreboard.cpp:101-107,120-124). The RTL reserves rd and the written xregs when the staged instruction fires (hw/rtl/core/VX_scoreboard_table.sv:110-119).

**Release in SimX.**
1. When an instruction commits, SimX first writes its result into the register file, inside `retire()` (sim/simx/core.cpp:1239-1240).
2. An instruction may be split into several SIMD packets. SimX releases the destination only after the last of them has committed. It counts commits up to `num_pkts` (sim/simx/core.cpp:1241-1243; sim/simx/scoreboard.cpp:134-143). The dispatcher sets `num_pkts`. The source comments say this is because cache responses can finish out of order (sim/simx/dispatcher.cpp:131-143; sim/simx/instr_trace.h:61-64).
3. CSR fields are released on the eop packet (sim/simx/core.cpp:1245-1246).
4. `release()` does not clear the bit at once. It queues the clear with `due = now + kReleaseDelay`, where kReleaseDelay = 2 (sim/simx/scoreboard.h:73-75; sim/simx/scoreboard.cpp:109-118).
5. The scoreboard's `on_tick` clears every entry whose due cycle has arrived (sim/simx/scoreboard.cpp:44-56). It keeps ticking while any release is pending (sim/simx/scoreboard.h:66; sim/common/simobject.h:1056-1063).

**Visibility.** A unit with `on_tick()` joins its domain's scan list when it is created, after the units its constructor made (sim/common/simobject.h:1658-1665). `add_scan` appends to that list in creation order (sim/common/simobject.h:347-370). Each cycle, `tick_domain` visits the ready set in that order (sim/common/simobject.h:1889-1904). A task belongs to the build domain in force when it is constructed (sim/common/simobject.h:796). The core builds the scoreboard inside its own constructor (sim/simx/core.cpp:1570, 155-157). A search of sim/simx/core.cpp finds no `DomainScope`, so the scoreboard shares the core's domain (sim/common/simobject.h:796). The core is built through `create_object` (sim/simx/socket.cpp:328; sim/common/simobject.h:1050), which adds it to the scan only after its constructor returns, so the scoreboard comes earlier in the scan (sim/common/simobject.h:1658-1665). This matters because order across domains is not observable (sim/common/simobject.h:1778-1779). Within the core's tick, commit runs before issue (sim/simx/core.cpp:518-521). The header comment states the timing: the destination is written to the register file the cycle after commit, clears in the scoreboard the cycle after that, and a dependent instruction sees it free from then on (sim/simx/scoreboard.h:44-46). That is, an instruction that commits in cycle C has its register written back in C+1 and cleared in C+2. The code reaches C+2 by a different route: it writes the register file in the commit cycle and queues the clear for now + 2 (sim/simx/core.cpp:1239-1240; sim/simx/scoreboard.cpp:109-118). The header comment gives the reason for the delay: a write-back from the commit arbiter's output register, then a registered readiness at issue (sim/simx/scoreboard.h:73-75). The comment at sim/simx/scoreboard.h:44-46 says the register file is written the cycle after commit. The code writes it in `retire()` in the commit cycle (sim/simx/core.cpp:1239-1240; sim/simx/opc_unit.cpp:105-150). Likewise, sim/simx/scoreboard.h:57-59 says CSR fields free once the last packet commits, but the code releases them on the eop packet (sim/simx/core.cpp:1245-1246).

**Bypass.** SimX has no forwarding path. A dependent instruction reads its operands from the register file after the bit clears (sim/simx/operands.cpp:195-210; sim/simx/opc_unit.cpp:69-93). In the RTL, a case-insensitive search for "bypass" and "forward" in hw/rtl/core/VX_operands.sv, VX_opc_unit.sv and VX_opc_gpr_bank.sv found no match. Whether the RTL operand path has a bypass is not determined from this search. The GPR bank RAM is instantiated with RDW_MODE ("R") (hw/rtl/core/VX_opc_gpr_bank.sv:81-89).

**Release in the RTL.** The RTL clears rd on `wb_valid && wb_eop`, so it releases on the eop beat, not after counting packets (hw/rtl/core/VX_scoreboard_table.sv:73,99-108). The commit slice drives `writeback_if` from the output of its commit arbiter (hw/rtl/core/VX_commit_slice.sv:59-74,101-115). The readiness check compares each operand with the register being released in the same cycle (hw/rtl/core/VX_scoreboard_table.sv:140-147). The result goes into the flop `operands_ready_r`, which the arbiter reads in the next cycle (hw/rtl/core/VX_scoreboard_table.sv:199-210; hw/rtl/core/VX_scoreboard.sv:122,161). The flop and its fire/hold evaluation restate V015. Two things are not determined from source: whether the RTL eop beat is always an instruction's last beat, and the exact number of cycles from commit grant to dependent issue in the RTL.

### Interplay with the ibuffer: only the head is visible

Each warp has its own ibuffer port in SimX, with capacity IBUF_SIZE + 1. The extra entry stands for the staging register (sim/simx/core.cpp:106,176-179). In each cycle, the issue stage looks at the instruction at the head of each warp's buffer and nothing behind it (`ibuffer->peek()`). For a macro-op, it looks at the current micro-op (sim/simx/core.cpp:840-850). If the head is blocked by the scoreboard, that warp does not request issue this cycle (sim/simx/core.cpp:875-890). Independent instructions behind the head in the same warp wait as well, because the buffer is popped only when the head issues (sim/simx/core.cpp:847,935,982-995). Other warps of the same issue slice can still request (sim/simx/core.cpp:840-926). PER_ISSUE_WARPS is NUM_WARPS / ISSUE_WIDTH (sim/simx/constants.h:147). With ISSUE_WIDTH = 1, every warp competes in a single slice, since warp `wid = w * ISSUE_WIDTH + iw` (sim/simx/constants.h:147; sim/simx/core.cpp:840-841).

A warp is not ready unless its head passes the scoreboard (sim/simx/core.cpp:875-891,922). A warp whose head passes is still skipped when:
- its micro-op sequencer is starting (sim/simx/core.cpp:867-871,893-895);
- another warp holds the issue lock (sim/simx/core.cpp:898-901);
- the slice's yield mask names this warp. `issue_yield_` holds one warp index per slice. It is set when that warp issued a yielding micro-op while at least two yielding warps requested, and it masks the warp for one cycle (sim/simx/core.cpp:838-839,902-904,976-980);
- the FU credit flag `fu_full_seen_` is set for its target unit. Credits also count ops still in operand collection, and the warp sees the flag as of two cycles back (sim/simx/core.cpp:906-911);
- with the RTU enabled, no ray-pool slot can be reserved (sim/simx/core.cpp:912-921).

A grant also needs the operand port not to be full (sim/simx/core.cpp:930). One warp is then chosen from the ready set (sim/simx/core.cpp:930-943). The choice uses a greedy round-robin arbiter up to 8 warps per slice and a greedy matrix arbiter above that (V011; sim/simx/core.cpp:112-113).

In the RTL, one staged instruction per warp is presented to the arbiter. Readiness considers only two instructions, the staged one and the ibuffer head (VA01; hw/rtl/core/VX_scoreboard.sv:82-95,161; hw/rtl/core/VX_scoreboard_table.sv:133-134,166-172). It is computed from their register and xreg hazards, the same-cycle release, and the target unit's "going full" credit state (V014; hw/rtl/core/VX_scoreboard_table.sv:140-151,166-178).

### What a "scrb" stall counts

**SimX.** Each issue slice keeps a flag `any_scrb_blocked`, cleared at the start of each cycle. The flag is set when any warp's head micro-op fails the scoreboard check (sim/simx/core.cpp:835,875-890). After the grant block, whatever its outcome, `scrb_stalls` goes up by one if the flag is set (sim/simx/core.cpp:1019-1022). The count therefore has these properties:
- It is at most one per slice per cycle, however many warps are blocked (sim/simx/core.cpp:835,890,1019-1022).
- It does not depend on whether another warp issued in that cycle, and it is taken even when the operand port is full (sim/simx/core.cpp:930,1019-1022).
- It counts only register and CSR hazards, because `in_use` tests only CSR fields and registers (sim/simx/scoreboard.cpp:58-77).

A warp whose head passes the scoreboard but is skipped for the lock, the yield mask, the sequencer start or the FU credit flag does not add to `scrb_stalls` (sim/simx/core.cpp:891-911). A warp that fails the scoreboard counts whatever else would block it, because the scoreboard test comes first (sim/simx/core.cpp:875-891). The separate counters alu, fpu, lsu, sfu and tcu count something else: an operand-stage output that fails to enter its unit's dispatch queue (sim/simx/core.cpp:811-830).

**Reporting.** The CSR `VX_CSR_MPM_STALL_SCRB` returns `scrb_stalls` (sim/simx/csr_unit.cpp:153). The runtime prints "scrb" as a percentage of cycles × issue_width. The per-core report does this only when num_cores > 1 (sw/runtime/common/perf.cpp:383,408,411,427). The totals report does the same (sw/runtime/common/perf.cpp:472,497,512).

**RTL.** STALL_SCRB adds one per issue slice per cycle when any staged instruction in that slice is valid but not ready (hw/rtl/core/VX_scoreboard.sv:65-80). The slice counts are summed and read as `VX_CSR_MPM_STALL_SCRB` (hw/rtl/core/VX_issue_slice.sv:60; hw/rtl/core/VX_issue.sv:38; hw/rtl/core/VX_csr_mpm.sv:75). Because RTL readiness includes the going-full credit check, the RTL count also includes cycles blocked only by a unit's going-full (almost-full) credit state (V069; hw/rtl/core/VX_scoreboard_table.sv:174-178; hw/rtl/core/VX_scoreboard.sv:43-57).

### SimX vs RTL summary

| Aspect | SimX | RTL |
|---|---|---|
| Per-warp state | 32-bit int and float masks plus 3 CSR bits (scoreboard.cpp:19-27; instr.h:242-246) | `inuse_regs[NUM_REGS]` plus 3 xregs (VX_scoreboard_table.sv:67-68) |
| Checked operands | rd (WAW), up to 3 sources (RAW), CSR fields (scoreboard.cpp:58-77) | rd, rs1-rs3, xreg masks (VX_scoreboard_table.sv:76-84,141-151) |
| Reserve point | Issue to the operand stage (core.cpp:942-964) | Staging fire (VX_scoreboard_table.sv:110-119) |
| Release trigger | rd: last of `num_pkts` packets commits (core.cpp:1241-1243); CSR fields: eop packet (core.cpp:1245-1246) | Writeback beat with eop (VX_scoreboard_table.sv:73) |
| Release latency | Clear queued for commit cycle + 2 (scoreboard.h:75; scoreboard.cpp:115-116) | Same-cycle compare into a readiness flop (VX_scoreboard_table.sv:140-147,199-208) |
| Issue candidates | Head of each warp's ibuffer (core.cpp:840-850) | Staged instruction per warp (VX_scoreboard.sv:161); readiness is precomputed from the staged instruction or the ibuffer head (VX_scoreboard_table.sv:166-172) |
| scrb counter | Register/CSR hazard only, at most +1 per slice per cycle (core.cpp:875-890,1019-1022) | Valid and not ready, including unit going-full, at most +1 per slice per cycle (VX_scoreboard.sv:65-80; VX_issue.sv:38) |
