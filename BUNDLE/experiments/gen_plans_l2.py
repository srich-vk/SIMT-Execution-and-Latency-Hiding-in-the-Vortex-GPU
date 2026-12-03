#!/usr/bin/env python3
"""Plans for the level-2 / level-3 batch (3 Dec), spread over several RCE nodes.

Envelopes (level 1, as memory bandwidth per compute; real-part ratios still to be retrieved):
  D = default memory (HBM2 model, DATA_RATE 800, 2 channels)   E = DATA_RATE 200 (4x less bandwidth)
Experiments (exp labels; CSV key = exp,app,warps,threads,latency,issue_width):
  G0           gate: vecadd 4x4 must give 350,980 cycles on every node
  L2bE         edge baselines at (8,16) (8,32) (16,32)         [D baselines = existing E1 rows]
  L2ln{K}{D,E} 32-thread warps on K = 16/8/4 ALU+FPU+SFU lanes (LSU lanes stay 32), warps 8 and 16
               (FPU_QUEUE_SIZE etc. left to Vortex's own lane scaling, which keeps per-instruction capacity)
  L2c{C}x{T}{D,E}  16 lanes as C cores x T threads (1x16 2x8 4x4 8x2), 8 warps/core, L2 on, fixed total work
  M3r{rate}    data rate 200/400/1600 at (16,4) and (32,16)    [rate 800 = existing E1 rows]
  L2p{z,b,zb}{D,E}  compiler variants (regression kernels only; OpenCL is compiled by PoCL):
               z = Zicond off, b = -vortex-branch-divergence=0, zb = both; at (8,16) and (16,4)
Usage: python3 gen_plans_l2.py <outdir>
"""
import sys, pathlib, collections
HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)

rows = [l.rstrip("\n").split("\t") for l in open(HERE / "apps.tsv") if l.strip() and not l.startswith("app\t")]
APPS = [r[0] for r in rows if "Phase 3 only" not in r[3]]
ARGS = {r[0]: r[1] for r in rows}
REG = [a for a in APPS if not a.startswith("ocl_")]
# median wall seconds per app at w4-16 x t16-32 (E1), used only to balance the plan lines
BASE = dict(relu=122, ocl_cfd=40, vecadd=98, sgemmx=24, jacobi=19, async_barrier=20, raycast=19, mstress=15,
            arith=13, conv3=11, madmax=7, ocl_srad=10, ocl_hotspot=9, dotproduct=9, diverge=6, mixfu=6,
            ocl_pathfinder=6, pathfinder=6, dropout=6, uniform_ld=5, ocl_bfs=6, sort=5, ocl_nw=5, sgemv=2,
            sgemm=2, diverge_loop=2, diverge_large=3)
EDGE = "-DVX_CFG_PLATFORM_MEMORY_DATA_RATE=200"

def per_total(app, total):           # {PER:N} sized on the total hardware threads (multi-core runs)
    a = ARGS[app]
    import re
    return re.sub(r"\{PER:(\d+)\}", lambda m: str(int(m.group(1)) // total), a)

def lines_for(exp, w, t, apps, cfg=(), extra=(), factor=1.0, target=150):
    """Group apps into plan lines of about `target` estimated seconds; long apps alone."""
    opts = []
    if cfg: opts.append("cfg=" + ",".join(cfg))
    opts += list(extra)
    o = (" " + ";".join(opts)) if opts else ""
    items = sorted(apps, key=lambda a: -BASE.get(a, 10))
    groups, cur, cs = [], [], 0.0
    for a in items:
        c = BASE.get(a, 10) * factor
        if cur and cs + c > target: groups.append((cs, cur)); cur, cs = [], 0.0
        cur.append(a); cs += c
    if cur: groups.append((cs, cur))
    return [(cs, f"{exp} {w} {t} 0 1 {','.join(g)}{o}") for cs, g in groups]

default, variants = [], {"z": [], "b": [], "zb": []}
for w, t in ((8, 16), (8, 32), (16, 32)):
    default += lines_for("L2bE", w, t, APPS, cfg=[EDGE], factor=1.5)
for K in (16, 8, 4):
    lanes = [f"-DVX_CFG_NUM_ALU_LANES={K}", f"-DVX_CFG_NUM_FPU_LANES={K}", f"-DVX_CFG_NUM_SFU_LANES={K}"]
    for env, ecfg, ef in (("D", [], 1.0), ("E", [EDGE], 1.5)):
        for w in (8, 16):
            default += lines_for(f"L2ln{K}{env}", w, 32, APPS, cfg=lanes + ecfg, factor=ef * (0.5 + 16 / K))
for C, T in ((1, 16), (2, 8), (4, 4), (8, 2)):
    ov = [f"args.{a}={per_total(a, C * 8 * T)}" for a in APPS if "{PER:" in ARGS[a]]
    for env, ecfg, ef in (("D", [], 1.2), ("E", [EDGE], 1.8)):
        default += lines_for(f"L2c{C}x{T}{env}", 8, T, APPS, cfg=ecfg, extra=[f"cores={C}", "l2=1"] + ov, factor=ef)
for rate, rf in ((200, 2.0), (400, 1.4), (1600, 1.0)):
    for w, t, tf in ((16, 4, 1.5), (32, 16, 1.0)):
        default += lines_for(f"M3r{rate}", w, t, APPS, cfg=[f"-DVX_CFG_PLATFORM_MEMORY_DATA_RATE={rate}"], factor=rf * tf)
for v in variants:
    for env, ecfg, ef in (("D", [], 1.0), ("E", [EDGE], 1.5)):
        for w, t, tf in ((8, 16, 1.0), (16, 4, 1.5)):
            variants[v] += lines_for(f"L2p{v}{env}", w, t, REG, cfg=ecfg, factor=ef * tf, target=100)

# spread default lines over the nodes by worker count (longest-processing-time first)
NODES = {"node01": 50, "node02": 80, "node03": 70, "node04": 40}
load = {n: 0.0 for n in NODES}; plan = collections.defaultdict(list)
for cs, line in sorted(default, key=lambda x: -x[0]):
    n = min(NODES, key=lambda k: load[k] / NODES[k]); load[n] += cs; plan[n].append(line)
for n in NODES:
    (OUT / f"{n}_def.txt").write_text("G0 4 4 0 1 vecadd\n" + "\n".join(plan[n]) + "\n")
(OUT / "node05_def.txt").write_text("G0 4 4 0 1 vecadd\n")
for v, ls in variants.items():
    (OUT / f"node05_{v}.txt").write_text("\n".join(l for _, l in sorted(ls, key=lambda x: -x[0])) + "\n")
nruns = lambda ls: sum(len(l.split()[5].split(",")) for _, l in ls)
print("default runs", nruns(default), "lines", len(default), {n: round(load[n] / NODES[n]) for n in NODES})
print("variant runs", {v: nruns(ls) for v, ls in variants.items()})
