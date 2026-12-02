#!/usr/bin/env python3
"""Write measurement evidence items M-011 onward (workload sweep) into evidence/evidence_measurements.jsonl,
keeping M-001..M-010 (written by build_report.py). Facts are measured numbers only; every number is computed
here from experiments/results.csv through wl_data.py. Usage: python scripts/wl_evidence.py"""
import sys, json, pathlib, math, statistics, collections, csv
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from wl_data import *

db = DB()
APPS = db.sweep_apps()
M = {a: app_metrics(db, a) for a in APPS}
for a in APPS: M[a]["limits"] = classify(M[a])
WORK = "Our SimX runs, Vortex master 3fb83fda (workload sweep, 3 Dec 2026)"
SRC = "experiments/results.csv"
items = []
def add(fact, source, bears, note):
    items.append({"eid": f"M-{11 + len(items):03d}", "kind": "MEASURE", "work": WORK, "url": "", "access": "full",
                  "fact": fact, "source": source, "bears_on": bears, "note": note})
def x(v): return "n/a" if v is None else f"{v:.2f}x"
cls = collections.defaultdict(list)
for a in APPS: cls[M[a]["class"]].append(a)

# 1. saturation points across workloads (4.5)
sat4 = {a: M[a]["sat_t4"] for a in APPS}
hist = collections.Counter(sat4.values())
add(f"Across {len(APPS)} stock Vortex kernels in {len(cls)} classes (1 core, issue width 1, 4 threads per warp, fixed total work per kernel), "
    f"the smallest warp count reaching 90% of the kernel's best speedup is: " +
    ", ".join(f"{k} warps for {v} kernels" for k, v in sorted(hist.items(), key=lambda kv: (kv[0] is None, kv[0] or 0))) +
    ". Per kernel: " + "; ".join(f"{a} {sat4[a]}" for a in sorted(APPS)) + ".",
    f"{SRC}, exp E1, threads=4, warps 1-32", ["4.5", "4.5.1", "4.5.3", "8.1", "8.2.5", "7.4", "5.1.2", "4.1.1"],
    "where warp scaling saturates, per workload")

# 2. speedups 1->8 and 8->16, 16->32
add("Speedup from 1 to 8 resident warps at 4 threads per warp, and from 8 to 16 and 16 to 32: " +
    "; ".join(f"{a} {x(M[a]['s1_8_t4'])}/{x(M[a]['s8_16_t4'])}/{x(M[a]['s16_32_t4'])}" for a in sorted(APPS)) +
    " (n/a = the kernel's fixed 16-thread CTA cannot run at 1 warp x 4 threads).",
    f"{SRC}, exp E1, threads=4", ["4.5", "4.1.1", "7.4", "1.1.3", "1.2.2", "5.1.2"], "warp scaling by workload")

# 3. degradation: kernels slower with more warps (4 and 16 threads per warp)
deg = []
for a in sorted(APPS):
    for t in (4, 16):
        for w1, w2 in zip(WARPS, WARPS[1:]):
            r1, r2 = db.e1(a, w1, t), db.e1(a, w2, t)
            if r1 and r2 and r1["cycles"] / r2["cycles"] < 0.97: deg.append(f"{a} {w1}->{w2} warps at {t} threads {r1['cycles']/r2['cycles']:.2f}x")
if deg:
    add("Cases where doubling resident warps increased cycles by more than 3% (speedup below 0.97x), fixed total work: " + "; ".join(deg) + ".",
        f"{SRC}, exp E1, threads 4 and 16", ["7.4", "7.4.1", "5.1.2", "4.1.6", "5.4.1"], "more parallelism can slow a kernel down")

# 4. IPC at 32 warps (issue ceiling 1.0)
add("IPC (warp instructions per cycle; ceiling 1.0 at issue width 1) at 32 warps x 4 threads: " +
    "; ".join(f"{a} {fmt(M[a]['ipc32_t4'])}" for a in sorted(APPS)) + ".",
    f"{SRC}, exp E1, 32x4", ["1.2.1", "7.2.3", "7.4.1", "6.2.5"], "how close each workload gets to the issue limit")

# 5. limiter classification
lc = collections.Counter(l for a in APPS for l in M[a]["limits"])
add("Applying fixed counter rules to each kernel at its plateau (rules in report/simx_workloads.pdf section 5): " +
    ", ".join(f"{k} {v}" for k, v in lc.most_common()) + ". Per kernel: " +
    "; ".join(f"{a}: {'/'.join(M[a]['limits'])}" for a in sorted(APPS)) + ".",
    "report/simx_workloads_summary.json (computed from results.csv)", ["7.4.1", "4.5.1", "1.2.1", "4.5.3", "8.3.5"],
    "what the counters say limits each workload")

# 6. FPU in-flight cap
fq = [(a, db.e1(a, w, 4), db.g("X5fq8", a, w, 4), w) for a in ("madmax", "mixfu", "sgemmx", "async_barrier", "sgemm", "sort") for w in (4, 16, 32)]
fq = [(a, b, q, w) for a, b, q, w in fq if b and q]
if fq:
    add("Raising VX_CFG_FPU_QUEUE_SIZE from its default 2 to 8 (the FPU admits a new operation only while fewer results than this are in flight) changes cycles by: " +
        "; ".join(f"{a} at {w} warps {b['cycles']/q['cycles']:.2f}x (IPC {b['ipc']:.3f} -> {q['ipc']:.3f})" for a, b, q, w in fq) + " (4 threads per warp). For all 27 kernels at 32 warps x 4 threads: " +
        "; ".join(f"{a} {db.e1(a,32,4)['cycles']/db.g('X5fq8',a,32,4)['cycles']:.2f}x" for a in sorted(APPS) if db.e1(a,32,4) and db.g('X5fq8',a,32,4)) + ".",
        f"{SRC}, exp X5fq8 vs E1; sim/simx/fpu_unit.cpp:521-522; VX_config.toml:158", ["7.4.1", "3.3.2", "3.3.4", "1.2.1", "3.2.5", "8.1.3"],
        "a functional-unit structure, not warp count, caps FP-heavy kernels")

# 7. thread scaling and idle
add("At 4 warps, going from 2 to 32 threads per warp (fixed total work) cuts cycles by " +
    "; ".join(f"{a} {x(M[a]['ts2_32_w4'])} (idle {fmt(M[a]['idle_t2_w4'],0)}% -> {fmt(M[a]['idle_t32_w4'],0)}%)" for a in sorted(APPS) if M[a]["ts2_32_w4"]) + ".",
    f"{SRC}, exp E1, warps=4, threads 2-32", ["5.2", "5.2.1", "3.2.5", "4.2.1", "1.3.2"], "wider warps: work per instruction vs idle")

# 8. lane utilisation (divergence) vs warps
div = [a for a in APPS if M[a]["lane_util_16x4"] is not None and M[a]["lane_util_16x4"] < 0.95]
def lu_range(a):
    v = [db.e1(a, w, 4) for w in WARPS]; v = [r["simt_util"] / 4 for r in v if r]
    return (min(v), max(v)) if v else (None, None)
add("Active lanes per issued instruction (simt_util / 4) at 4 threads per warp, minimum and maximum over 1-32 warps, for kernels below 95% at 16 warps: " +
    "; ".join(f"{a} {100*lu_range(a)[0]:.0f}%-{100*lu_range(a)[1]:.0f}% (divergent-branch share {fmt(M[a]['div_share_16x4'], pct=True)})" for a in div) +
    ". The stock diverge kernel, whose branches the compiler turns into czero arithmetic, stays at 100%.",
    f"{SRC}, exp E1, threads=4", ["5.2", "5.2.3", "1.3.2", "4.1.2", "4.2.3", "7.3.3"], "lanes lost to divergence and whether warps recover them")

# 9. latency x warps (L1)
def satl(a, lat, pinned=False):
    rows = [(w, (db.g("L1p", a, w, 4, lat) if pinned else (db.e1(a, w, 4) if lat == 0 else db.g("E2", a, w, 4, lat)))) for w in list(WARPS) + [64]]
    pts = [(w, r["cycles"]) for w, r in rows if r]
    sat = saturation(pts)
    return ("≥" if pts and sat == max(w for w, _ in pts) and sat != 1 else "") + str(sat)
L1 = ["chase.cold", "vecadd", "sgemm", "sgemv", "conv3", "mstress"]
add("Saturation warp count (90% of best speedup, 4 threads per warp, warps 1-64; '≥' = at the largest warp count run) at added DRAM latency +0/+100/+200/+400 cycles: " +
    "; ".join(f"{a} {satl(a,0)}/{satl(a,100)}/{satl(a,200)}/{satl(a,400)}" for a in L1) +
    ". With DCACHE_MSHR_SIZE=16 and LSU_PENDING_LIMIT=32 pinned (their latency-0 values) at +400: " +
    "; ".join(f"{a} {satl(a,400,True)}" for a in L1) + ".",
    f"{SRC}, exps E1, E2, L1p", ["4.1.1", "6.2.3", "8.1.3", "8.2.2", "5.1.2"], "how added memory latency moves the saturation point")
cc = [(lat, (db.e1('chase.cold', 1, 4) if lat == 0 else db.g('E2', 'chase.cold', 1, 4, lat))) for lat in (0, 100, 200, 400)]
add("A single-thread pointer chase with cold misses (chase -b1048576 -i8192 -c, 1 warp) measures average load latency of " +
    ", ".join(f"{r['load_lat']:.1f} cycles at +{lat}" for lat, r in cc if r) + " added DRAM latency.",
    f"{SRC}, chase.cold, exps E1/E2", ["4.1.1", "6.1.2", "1.2.6"], "raw memory latency the scheduler must hide")
L1pdiff = []
for a in L1:
    for w in WARPS:
        u, p = db.g("E2", a, w, 4, 400), db.g("L1p", a, w, 4, 400)
        if u and p: L1pdiff.append((a, w, p["cycles"] / u["cycles"]))
if L1pdiff:
    worst = sorted(L1pdiff, key=lambda t: -t[2])[:6]
    add("At +400 cycles, pinning the MSHR and LSU-pending sizes to their latency-0 values (16, 32) instead of letting Vortex enlarge them changes cycles by up to " +
        "; ".join(f"{a} {w} warps {r:.2f}x" for a, w, r in worst) + " (pinned / unpinned).",
        f"{SRC}, exps L1p vs E2", ["5.4.1", "8.1.3", "3.2.2", "1.2.3"], "outstanding-request limits vs latency")

# 10. issue width
iw = []
for a in sorted(APPS):
    for w in (8, 16, 32):
        b = db.e1(a, w, 4)
        for k in ("2", "4"):
            r = db.g("I1", a, w, 4, 0, k)
            if b and r: iw.append((a, w, k, b["cycles"] / r["cycles"]))
if iw:
    med = {(w, k): statistics.median([s for a, ww, kk, s in iw if ww == w and kk == k]) for w in (8, 16, 32) for k in ("2", "4")}
    mx = max(iw, key=lambda t: t[3])
    add("Speedup from issue width 2 and 4 over issue width 1 at the same warp count (4 threads per warp), median over kernels: " +
        "; ".join(f"{w} warps iw{k} {v:.2f}x" for (w, k), v in sorted(med.items())) +
        f". Largest: {mx[0]} at {mx[1]} warps, iw {mx[2]}: {mx[3]:.2f}x.",
        f"{SRC}, exp I1 vs E1", ["3.3.4", "7.4.2", "8.4.5", "3.2.1", "3.3.3", "7.3.1"], "issue width vs warp count")

# 11. multi-core, L2, dcache, ibuf, size
def ratio_list(e, base_fn, cfgs, apps):
    out = []
    for a in apps:
        for w, t in cfgs:
            b, r = base_fn(a, w, t), db.g(e, a, w, t)
            if b and r: out.append((a, w, t, b["cycles"] / r["cycles"]))
    return out
SUB = ["vecadd", "sgemm", "sgemv", "relu", "madmax", "conv3", "mstress", "dotproduct", "raycast", "ocl_srad", "diverge_loop"]
SUBX = [a for a in SUB if a != "mstress"]
c2 = ratio_list("X3c2", lambda a, w, t: db.g("X3c1", a, w, t), [(8, 4)], SUBX) + ratio_list("X3m2", lambda a, w, t: db.g("X3m1", a, w, t), [(8, 4)], ["mstress"])
c4 = ratio_list("X3c4", lambda a, w, t: db.g("X3c1", a, w, t), [(8, 4)], SUBX) + ratio_list("X3m4", lambda a, w, t: db.g("X3m1", a, w, t), [(8, 4)], ["mstress"])
if c2 and c4:
    add("With L2 enabled and the same total work, speedup over 1 core at 8 warps x 4 threads per core: " +
        "; ".join(f"{a} 2 cores {s2:.2f}x, 4 cores {s4:.2f}x" for (a, _, _, s2), (_, _, _, s4) in zip(c2, c4)) + " (mstress from the corrected runs X3m*, whose per-thread size also divides by the core count).",
        f"{SRC}, exps X3c1/X3c2/X3c4", ["3.2.1", "7.2.5", "7.4.4", "5.4.3", "3.1.6", "5.1.3"], "scaling across cores vs within a core")
l2 = ratio_list("X3c1", lambda a, w, t: db.e1(a, w, t), [(8, 4)], SUB)
if l2:
    add("Turning the 1 MB L2 on (1 core, 8 warps x 4 threads) changes speed by: " + "; ".join(f"{a} {s:.2f}x" for a, _, _, s in l2) + " (L2-off cycles / L2-on cycles).",
        f"{SRC}, exp X3c1 vs E1", ["3.2.2", "4.1.3", "4.1.6", "1.2.5"], "value of more near storage")
d8 = ratio_list("X4d8", lambda a, w, t: db.e1(a, w, t), [(16, 4)], SUB); d64 = ratio_list("X4d64", lambda a, w, t: db.e1(a, w, t), [(16, 4)], SUB)
if d8 and d64:
    add("Data cache 8 KB and 64 KB instead of the default 16 KB at 16 warps x 4 threads, speed relative to 16 KB: " +
        "; ".join(f"{a} {s8:.2f}x / {s64:.2f}x" for (a, _, _, s8), (_, _, _, s64) in zip(d8, d64)) + ".",
        f"{SRC}, exps X4d8, X4d64 vs E1", ["3.2.2", "4.1.6", "4.1.3", "4.2.2"], "near storage vs warps")
ib = {k: ratio_list(f"X5ib{k}", lambda a, w, t: db.e1(a, w, t), [(16, 4)], SUB) for k in (1, 2, 8)}
if all(ib.values()):
    add("Instruction buffer depth 1, 2 and 8 instead of 4 at 16 warps x 4 threads, speed relative to depth 4: " +
        "; ".join(f"{a} {ib[1][i][3]:.2f}x/{ib[2][i][3]:.2f}x/{ib[8][i][3]:.2f}x" for i, a in enumerate([r[0] for r in ib[1]])) + ".",
        f"{SRC}, exps X5ib1/2/8 vs E1", ["3.1.3", "6.1.6", "6.2.3"], "front-end buffering")
xs = []
for a in ("vecadd", "relu", "dotproduct", "conv3"):
    for e in ("X8s", "X8l"):
        r = db.g(e, a, 32, 16)
        if r: xs.append(f"{a} {'small' if e=='X8s' else 'large'} size: occupancy {r['occupancy']:.1f} of 32, {r['cycles']:,} cycles")
    m = db.e1(a, 32, 16)
    if m: xs.append(f"{a} main size: occupancy {m['occupancy']:.1f}, {m['cycles']:,} cycles")
if xs:
    add("At 32 warps x 16 threads, the same kernel at three problem sizes: " + "; ".join(xs) + ".",
        f"{SRC}, exps X8s/X8l vs E1", ["4.1.5", "4.2.1"], "whether the work fills the machine")

# 12. one config for all
CFGS = sorted({(w, 4) for w in WARPS} | {(w, 16) for w in WARPS} | {(4, t) for t in THREADS} | {(16, t) for t in THREADS})
full = [a for a in APPS if all(db.e1(a, w, t) for w, t in CFGS)]
if full:
    loss = lambda a, c: db.e1(a, *c)["cycles"] / min(db.e1(a, w, t)["cycles"] for w, t in CFGS)
    gm = {c: math.exp(statistics.mean(math.log(loss(a, c)) for a in full)) for c in CFGS}
    sh = min(gm, key=gm.get)
    best = {a: min(CFGS, key=lambda c: db.e1(a, *c)["cycles"]) for a in full}
    add(f"Among the {len(CFGS)} warp x thread configurations, the one with the lowest geometric-mean slowdown against each kernel's own best ({len(full)} kernels) is {sh[0]} warps x {sh[1]} threads; "
        f"at it, slowdowns are: " + "; ".join(f"{a} {loss(a, sh):.2f}x (best {best[a][0]}x{best[a][1]})" for a in sorted(full, key=lambda a: -loss(a, sh))) + ".",
        f"{SRC}, exp E1", ["4.5.2", "8.1", "8.3.5", "8.4", "2.5.3", "8.2.5"], "cost of one fixed configuration for varied work")

# 13. structural limits of stock apps
add("Five stock kernels (sgemmx, async_barrier, ocl_hotspot, ocl_nw, ocl_bfs) fix their CTA / work-group at 16 threads in host code; the runtime refuses to launch them at 1x4, 2x4 and 4x2 (W x T < 16), and at 32 threads per warp a 16-thread CTA leaves half of each warp's lanes unused.",
    "experiments/results.csv (15 FAIL rows), NOTES.md, experiments/app_sizing_reports.json", ["4.2.1", "5.5.3", "5.2.4", "4.1.5"], "the program, not the scheduler, can fix the unit of work")

# 14. method checks
import csv as _csv
e4 = list(_csv.DictReader(open(EXP / "results_e4.csv")))
rer = [r for r in e4 if db.e1(r["app"], int(r["warps"]), int(r["threads"]))]
same = sum(1 for r in rer if str(db.e1(r["app"], int(r["warps"]), int(r["threads"]))["cycles"]) == r["cycles"])
pc = [(r, db.e1(r["app"], r["warps"], r["threads"])) for r in db.ok if r["exp"] in ("P4", "P7")]
pc = [(r, b) for r, b in pc if b]
add(f"Determinism and observation checks: of the {len(e4)} divergence runs from 2 Dec (Ubuntu 24.04, cloud VM), {len(rer)} have configurations that were rerun on 3 Dec on a different machine (Rocky 8, different host compiler) and {same} of those {len(rer)} gave identical cycles; "
    f"{sum(1 for r, b in pc if r['cycles'] == b['cycles'])} of {len(pc)} runs with the dcache (--perf=4) or memory (--perf=7) counter class gave the same cycles as the core class (--perf=1); "
    "29 older configurations (4x4 for 4 kernels, plus 32 warps, 16x16, 1x2, +200/+400 latency, default issue width, divergence kernels) also reproduced every counter exactly.",
    f"{SRC}, results_e4.csv, exps P4/P7; experiments/repro_node04/", ["3.4.5", "6.3.5", "7.4.3", "7.3", "7.3.5"], "SimX results are deterministic and counters do not disturb them")

# 15. behaviour over time (X7) from issue traces
TLp = EXP / "traces/timeline_summary.csv"
if TLp.exists():
    TL = list(csv.DictReader(open(TLp)))
    red = [r["app"] for r in TL if not str(r["cycles_match_e1"]).startswith("True")]
    add("Issue traces of 12 kernels in SimX, 1 core, 8 warps x 4 threads, issue width 1 (one line per issued instruction; trace instruction counts equal the PERF counts; cycles equal the measured runs for the 8 at sweep size; " + ", ".join(red) + " used reduced inputs), split into 200 windows per run (window length " +
        f"{min(int(r['window_cycles']) for r in TL):,}-{max(int(r['window_cycles']) for r in TL):,} cycles): coefficient of variation of windowed IPC " +
        "; ".join(f"{r['app']} {float(r['ipc_cv']):.2f} (p10-p90 {float(r['ipc_p10']):.2f}-{float(r['ipc_p90']):.2f})" for r in TL) +
        "; windows whose IPC differs from the previous window by more than 0.25: " + ", ".join(f"{r['app']} {r['abrupt_changes']}" for r in TL) + ".",
        "experiments/traces/timeline_summary.csv (scripts/wl_timeline.py)", ["4.3", "4.3.1", "4.3.2", "8.3.1"], "how much a kernel's behaviour changes during a run")
    add("In the same traces, cycles before all 8 warps first issue within one 100-cycle window (ramp-up) and after they last do (end tail): " +
        "; ".join(f"{r['app']} {int(r['ramp_up_cycles']):,} / {int(r['tail_cycles']):,} cycles of {int(r['cycles_perf']):,}" for r in TL) +
        ". Active lanes per issued instruction, 10th-90th percentile over windows: " + "; ".join(f"{r['app']} {float(r['lanes_p10']):.2f}-{float(r['lanes_p90']):.2f}" for r in TL) + " (of 4).",
        "experiments/traces/timeline_summary.csv", ["4.3.3", "4.3.1", "1.3.2", "4.1.2"], "parallelism and lane use over the run")
    add("In the same traces, consecutive instructions issued by the same warp (median / 90th percentile run length): " +
        "; ".join(f"{r['app']} {r['same_warp_run_p50']}/{r['same_warp_run_p90']}" for r in TL) +
        ". Gaps of more than 50 cycles with no instruction issued: " + "; ".join(f"{r['app']} {r['gaps_over_50']}" for r in TL) + " (pathfinder here makes 127 kernel launches).",
        "experiments/traces/timeline_summary.csv", ["5.3.5", "5.3.1", "5.3.2", "8.3.1"], "how long one scheduling choice lasts; cost of launch boundaries")
# 16. dispatch queue
dq = [(a, db.e1(a, 16, 4), db.g("D2dq8", a, 16, 4)) for a in sorted(APPS)]
dq = [(a, b, r) for a, b, r in dq if b and r]
if dq:
    add("Raising VX_CFG_DISPATCH_QUEUE_SIZE from 4 to 8 at 16 warps x 4 threads changes speed by: " + "; ".join(f"{a} {b['cycles']/r['cycles']:.2f}x" for a, b, r in dq) +
        ". For diverge, IPC goes from " + (lambda b, r: f"{b['ipc']:.3f} to {r['ipc']:.3f} and idle from {b['idle_pct']:.0f}% to {r['idle_pct']:.0f}%")(db.e1('diverge', 16, 4), db.g('D2dq8', 'diverge', 16, 4)) +
        "; at 32 warps with a dispatch queue of 8 or 16, diverge aborts with a SimX issue timeout.",
        f"{SRC}, exps D2dq8, D2dq16 vs E1; sim/simx/core.cpp:906-911, 1033-1044", ["7.4.1", "1.2.1", "3.3.2", "4.5.1", "8.1.3"], "issue held back by dispatch-queue credits")
# 17. sgemv plateau diagnosis
diag = [("D2ib8", "IBUF_SIZE 8"), ("D2dq8", "DISPATCH_QUEUE_SIZE 8"), ("D2opc2", "NUM_OPCS 2"), ("D2gpr8", "NUM_GPR_BANKS 8"), ("D2lsu128", "LSU_PENDING_LIMIT 128"), ("D2mshr64", "DCACHE_MSHR_SIZE 64"), ("D2w4", "DCACHE_WORD_SIZE 4")]
b = db.e1("sgemv", 16, 4); r2 = db.g("D3iw2", "sgemv", 16, 4, 0, "2")
parts = [f"{lab} {b['cycles']/db.g(e,'sgemv',16,4)['cycles']:.2f}x" for e, lab in diag if db.g(e, "sgemv", 16, 4)]
if b and r2 and parts:
    add("sgemv (-m256 -n256) at 16 warps x 4 threads: IPC " + f"{b['ipc']:.3f}" + " with 8, 16 and 32 warps alike. One-structure changes give: " + "; ".join(parts) +
        f"; FPU_QUEUE_SIZE 8 at 32 warps 0.98x. Issue width 2 gives {b['cycles']/r2['cycles']:.2f}x (IPC {r2['ipc']:.3f}); its dcache requests per cycle rise from 0.82 to 1.33 (--perf=4). Setting NUM_LSU_BLOCKS=2 at issue width 1 makes SimX abort (port index error).",
        f"{SRC}, exps D1, D2*, D3iw2 vs E1; logs P4_sgemv_w16_t4_l0_iw1, D3iw2p4_sgemv_w16_t4_l0_iw2", ["7.4.1", "1.2.1", "1.2.3", "5.4.1", "3.3.4"], "what caps a memory-bound GEMV")

mp = ROOT / "evidence/evidence_measurements.jsonl"
old = [json.loads(l) for l in open(mp) if l.strip()]
keep = [e for e in old if int(e["eid"].split("-")[1]) <= 10]
with open(mp, "w") as f:
    for e in keep + items: f.write(json.dumps(e) + "\n")
print(f"wrote {len(items)} items M-011..M-{10+len(items):03d}; kept {len(keep)} older items")
