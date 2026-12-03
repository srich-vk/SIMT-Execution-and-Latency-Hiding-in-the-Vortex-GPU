#!/usr/bin/env python3
"""ISA-level measurements for the general design questions (report/general_questions.md):
 Q7  registers each regression kernel actually references (kernel_main + functions it calls) vs the fixed
     32 integer + 32 FP registers Vortex gives every thread (sim/simx/constants.h:71);
 Q8  dynamic instruction mix of the traced kernels (experiments/traces/*.trace.gz): every issued instruction's
     PC mapped to its opcode through llvm-objdump of the kernel binary that produced the trace.
Outputs: experiments/isa_registers.csv, experiments/isa_dynamic_mix.csv. Usage: python scripts/wl_isa.py"""
import re, gzip, csv, glob, subprocess, collections, pathlib, os
ROOT = pathlib.Path(__file__).resolve().parent.parent
EXP = ROOT / "experiments"
VH = os.environ.get("VORTEX_HOME", "/scratch/sricharan.v/vortex")
OBJ = os.environ.get("TOOLDIR", "/scratch/sricharan.v/tools") + "/llvm-vortex/bin/llvm-objdump"

INT = ["zero", "ra", "sp", "gp", "tp"] + [f"t{i}" for i in range(7)] + [f"s{i}" for i in range(12)] + [f"a{i}" for i in range(8)] + ["fp"]
FPR = [f"ft{i}" for i in range(12)] + [f"fs{i}" for i in range(12)] + [f"fa{i}" for i in range(8)]
SYM = re.compile(r"^([0-9a-f]+) <([^>]+)>:")
INS = re.compile(r"^([0-9a-f]+):\s+[0-9a-f]+\s+(\S+)\s*(.*)$")

def disasm(elf):
    out = subprocess.run([OBJ, "-d", "--no-show-raw-insn" if False else "-d", elf], capture_output=True, text=True).stdout
    funcs, cur, pcmap = collections.defaultdict(list), None, {}
    for line in out.splitlines():
        m = SYM.match(line.strip())
        if m: cur = m.group(2); continue
        m = INS.match(line.strip())
        if m and cur:
            pc, mn, ops = int(m.group(1), 16), m.group(2), m.group(3)
            funcs[cur].append((pc, mn, ops)); pcmap[pc] = mn
    return funcs, pcmap

def reachable(funcs, root="kernel_main"):
    seen, todo = set(), [root]
    while todo:
        f = todo.pop()
        if f in seen or f not in funcs: continue
        seen.add(f)
        for _, mn, ops in funcs[f]:
            for t in re.findall(r"<([^>+]+)>", ops):
                if t != f: todo.append(t)
    return seen

def regs_used(funcs, fs):
    ints, fps = set(), set()
    for f in fs:
        for _, mn, ops in funcs[f]:
            for tok in re.split(r"[\s,()]+", ops.split("<")[0]):
                if tok in INT and tok != "zero": ints.add("s0" if tok == "fp" else tok)
                elif tok in FPR: fps.add(tok)
    return ints, fps

def category(mn):
    m = mn.split(".")[0]
    if mn.startswith("vx_"): return "simt_control"
    if m in ("lw", "lh", "lb", "lhu", "lbu", "sw", "sh", "sb", "flw", "fsw", "fld", "fsd") or m.startswith(("amo", "lr", "sc")): return "memory"
    if m in ("fadd", "fsub", "fmul", "fdiv", "fsqrt", "fmadd", "fmsub", "fnmadd", "fnmsub", "fmin", "fmax"): return "fp_arith"
    if m.startswith("f") and m not in ("fence",): return "fp_move_convert_compare"
    if m in ("beq", "bne", "blt", "bge", "bltu", "bgeu", "beqz", "bnez", "blez", "bgez", "bltz", "bgtz", "bgt", "ble", "bgtu", "bleu",
             "j", "jal", "jalr", "ret", "call", "tail", "jr"): return "branch_jump"
    if m.startswith("csr") or m in ("ecall", "ebreak", "fence", "wfi", "mret"): return "csr_system"
    return "int_alu"

CATS = ["fp_arith", "int_alu", "memory", "branch_jump", "simt_control", "csr_system", "fp_move_convert_compare"]

def main():
    apps = [l.split("\t")[0] for l in open(EXP / "apps.tsv") if not l.startswith("app\t") and "Phase 3 only" not in l]
    # Q7
    rows = []
    for a in apps:
        if a.startswith("ocl_"): continue   # OpenCL kernels are compiled by PoCL at run time
        elfs = sorted(glob.glob(f"{VH}/build_w*/tests/regression/{a}/kernel.elf"))
        if not elfs: continue
        funcs, _ = disasm(elfs[0])
        root = next((r for r in ("kernel_main", "kernel_body", "main") if r in funcs), None)
        fs = reachable(funcs, root) if root else set()
        ints, fps = regs_used(funcs, fs)
        rows.append({"app": a, "functions": " ".join(sorted(fs)), "int_regs_used": len(ints), "fp_regs_used": len(fps),
                     "regs_used_of_64": len(ints) + len(fps), "unused_share": 1 - (len(ints) + len(fps)) / 64, "elf": elfs[0]})
    with open(EXP / "isa_registers.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    for r in rows: print(f"Q7 {r['app']:14s} int {r['int_regs_used']:2d}/32  fp {r['fp_regs_used']:2d}/32  used {r['regs_used_of_64']:2d}/64  ({', '.join(sorted(r['functions'].split()))[:60]})")
    # Q8
    plan = [l.rstrip("\n").split("\t")[0] for l in open(EXP / "traces/plan.txt") if l.strip()]
    mix = []
    LINE = re.compile(r"pipeline issue: .*?PC=0x([0-9a-f]+)")
    for i, a in enumerate(plan, 1):
        if a.startswith("ocl_"): continue
        elf = f"{VH}/build_t{i:02d}/tests/regression/{a}/kernel.elf"
        tr = EXP / f"traces/{a}_w8_t4.trace.gz"
        if not (os.path.exists(elf) and tr.exists()): continue
        _, pcmap = disasm(elf)
        cnt, unk, n = collections.Counter(), 0, 0
        with gzip.open(tr, "rt", errors="replace") as fh:
            for line in fh:
                m = LINE.search(line)
                if not m: continue
                n += 1; mn = pcmap.get(int(m.group(1), 16))
                if mn is None: unk += 1; continue
                cnt[category(mn)] += 1
        row = {"app": a, "issued": n, "unmapped": unk}
        for c in CATS: row[c] = cnt[c] / n
        mix.append(row)
        print(f"Q8 {a:14s} n={n} unmapped={unk} " + " ".join(f"{c}={100*row[c]:.1f}%" for c in CATS))
    with open(EXP / "isa_dynamic_mix.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(mix[0].keys())); w.writeheader(); w.writerows(mix)

if __name__ == "__main__":
    main()
