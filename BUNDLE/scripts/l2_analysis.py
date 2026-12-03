#!/usr/bin/env python3
"""Analysis of levels 2-5 from experiments/results.csv (+ .perf.jsonl) and experiments/results_l2.csv.
Pure Python (no numpy). Prints every number it reports; writes report/level2_5_results.txt with the same text.

Design space for levels 4-5: the 15 warp x thread configurations of the E1 grid that all 27 kernels ran
(1 core, issue width 1, default memory). Workload types: A dense+stencil, B streaming, C irregular+memlat,
D divergent, E sync+reduction (apps.tsv class column)."""
import csv, json, math, random, pathlib, collections, sys, io
ROOT = pathlib.Path(__file__).resolve().parent.parent
EXP = ROOT / "experiments"
out = io.StringIO()
def p(*a):
    s = " ".join(str(x) for x in a); print(s); out.write(s + "\n")

TYPE = {"dense": "A", "stencil": "A", "streaming": "B", "irregular": "C", "memlat": "C", "divergent": "D",
        "sync": "E", "reduction": "E"}
cls = {l.split("\t")[0]: l.split("\t")[2] for l in open(EXP / "apps.tsv") if l.strip() and not l.startswith("app\t")}
R, PJ = {}, {}
for f in ("results.csv", "results_l2.csv"):
    for r in csv.DictReader(open(EXP / f)):
        if r["status"] == "PASS" and r["cycles"]:
            R[(r["exp"], r["app"], int(r["warps"]), int(r["threads"]), int(r["latency"]))] = r
    for l in open(EXP / (f + ".perf.jsonl")):
        d = json.loads(l)
        PJ[(d["exp"], d["app"], d["warps"], d["threads"], d["latency"])] = d["perf"]
def val(e, a, w, t, k="cycles", lat=0):
    r = R.get((e, a, w, t, lat))
    return float(r[k]) if r and r[k] not in ("", None) else None
def MIX(a, w, t):   # instruction mix; old-app E1 rows have no perf record, so fall back to the nearest E1 run
    m = PJ.get(("E1", a, w, t, 0), {}).get("inst_mix")
    if not m:
        cands = sorted((abs(k[3] - t), abs(k[2] - w), k) for k, v in PJ.items() if k[0] == "E1" and k[1] == a and v.get("inst_mix"))
        m = PJ[cands[0][2]]["inst_mix"] if cands else {}
    return {k: float(v.rstrip("%")) / 100 for k, v in m.items()}
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
CFG = [(1, 16), (2, 16), (4, 4), (4, 8), (4, 16), (4, 32), (8, 4), (8, 16), (16, 2), (16, 4), (16, 8), (16, 16), (16, 32), (32, 4), (32, 16)]
APPS = sorted(a for a in cls if all(val("E1", a, w, t) for w, t in CFG))
T_OF = {a: TYPE[cls[a]] for a in APPS}
p(f"{len(APPS)} kernels x {len(CFG)} configurations; types:", dict(collections.Counter(T_OF.values())))

# ---------------------------------------------------------------- V1 warp width at fixed total threads
p("\n=== V1. Warp width at a fixed number of hardware threads (W x T = N): best width and lane utilization")
for N, opts in ((32, [(8, 4), (4, 8), (2, 16)]), (128, [(32, 4), (16, 8), (8, 16), (4, 32)]), (512, [(32, 16), (16, 32)])):
    best = collections.Counter()
    for a in APPS:
        c = {t: val("E1", a, w, t) for w, t in opts}
        best[(T_OF[a], min(c, key=c.get))] += 1
    p(f" N={N}: best T per type:", {ty: {t: n for (y, t), n in sorted(best.items()) if y == ty} for ty in "ABCDE"})
p(" lane utilization (simt_util / T) at N=128, by width T = 4 / 8 / 16 / 32:")
for ty in "ABCDE":
    for a in [a for a in APPS if T_OF[a] == ty]:
        u = [val("E1", a, w, t, "simt_util") / t for w, t in [(32, 4), (16, 8), (8, 16), (4, 32)]]
        c = [val("E1", a, w, t) for w, t in [(32, 4), (16, 8), (8, 16), (4, 32)]]
        p(f"   {ty} {a:15s} util " + " ".join(f"{x:4.0%}" for x in u) + "   cycles vs T=4: " + " ".join(f"{x / c[0]:.2f}" for x in c))

# ---------------------------------------------------------------- V2 warps needed vs latency
p("\n=== V2. Warps needed to saturate (cycles within 5% of the best over warps 1..32, 4 threads) vs added latency")
for a in ["vecadd", "sgemm", "sgemv", "conv3", "mstress", "chase.cold"]:
    row = []
    for lat in (0, 100, 200, 400):
        e = "E1" if lat == 0 else "E2"
        c = {w: val(e, a, w, 4, lat=lat) for w in (1, 2, 4, 8, 16, 32)}
        c = {w: x for w, x in c.items() if x}
        if len(c) < 4: row.append(f"{lat}:-"); continue
        m = min(c.values()); sat = min(w for w, x in c.items() if x <= 1.05 * m)
        ll = val(e, a, 32, 4, "load_lat", lat)
        row.append(f"lat+{lat}: sat {sat:>2} warps (load_lat {ll:.0f})" if ll else f"lat+{lat}: sat {sat}")
    p(f" {a:11s} " + " | ".join(row))

# ---------------------------------------------------------------- L4 features
p("\n=== L4a. Feature vector per kernel at 16 warps x 4 threads (counters from --perf=4/7 runs)")
FEAT = {}
for a in APPS:
    base = R[("E1", a, 16, 4, 0)]
    instrs, su = float(base["instrs"]), float(base["simt_util"])
    mix = MIX(a, 16, 4); fpu = mix.get("fpu", 0); sfu = mix.get("sfu", 0)
    p7 = PJ.get(("P7", a, 16, 4, 0), {}).get("memory", {}); dram_reqs = float(p7.get("reqs", 0) or 0)
    p4 = PJ.get(("P4", a, 16, 4, 0), {}).get("core0", {})
    dreq = float(p4.get("reqs", 0) or 0); dmiss = float(p4.get("miss_r", 0) or 0) + float(p4.get("miss_w", 0) or 0)
    I = (fpu * instrs * su) / (dram_reqs * 64) if dram_reqs else float("inf")
    S = max(val("E1", a, 1, 16) / val("E1", a, w, t) for w, t in CFG)
    d = 1 - val("E1", a, 16, 16, "simt_util") / 16
    r = dmiss / dreq if dreq else 0.0
    FEAT[a] = dict(I=I, S=S, d=d, r=r, s=sfu)
p(" I = FP thread-ops per DRAM byte; S = best speedup over 1x16 within the grid (achieved parallelism);")
p(" d = lane loss at 16-wide warps; r = dcache miss rate; s = SFU-class share (barriers, warp control)")
for ty in "ABCDE":
    for a in [a for a in APPS if T_OF[a] == ty]:
        f = FEAT[a]
        p(f"   {ty} {a:15s} I={f['I']:8.2f}  S={f['S']:5.2f}  d={f['d']:4.0%}  r={f['r']:4.0%}  s={f['s']:4.0%}")

# ---------------------------------------------------------------- L4 performance model
p("\n=== L4b. Model cycles(W,T) = max( a/(T*u_T), b, c/(W*T) ), fitted per kernel on the E1 grid")
p(" u_T = lane utilization at width T, taken from the other configurations with the same T (no leakage).")
def u_T(a, t, exclude=None):
    xs = [val("E1", a, w2, t2, "simt_util") / t2 for w2, t2 in CFG if t2 == t and (w2, t2) != exclude]
    return sum(xs) / len(xs) if xs else None
def pred(params, a, w, t, ex=None):
    la, lb, lc = params; u = u_T(a, t, ex) or (val("E1", a, w, t, "simt_util") / t)
    return max(math.exp(la) / (t * u), math.exp(lb), math.exp(lc) / (w * t))
def nm(f, x0, it=400):   # Nelder-Mead, 3 parameters
    n = len(x0); pts = [list(x0)] + [[x0[j] + (1.0 if j == i else 0) for j in range(n)] for i in range(n)]
    vals = [f(q) for q in pts]
    for _ in range(it):
        o = sorted(range(n + 1), key=lambda i: vals[i]); pts = [pts[i] for i in o]; vals = [vals[i] for i in o]
        c = [sum(pts[i][j] for i in range(n)) / n for j in range(n)]
        xr = [c[j] + (c[j] - pts[-1][j]) for j in range(n)]; fr = f(xr)
        if fr < vals[0]:
            xe = [c[j] + 2 * (c[j] - pts[-1][j]) for j in range(n)]; fe = f(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]: pts[-1], vals[-1] = xr, fr
        else:
            xc = [c[j] + 0.5 * (pts[-1][j] - c[j]) for j in range(n)]; fc = f(xc)
            if fc < vals[-1]: pts[-1], vals[-1] = xc, fc
            else:
                pts = [pts[0]] + [[pts[0][j] + 0.5 * (q[j] - pts[0][j]) for j in range(n)] for q in pts[1:]]
                vals = [f(q) for q in pts]
    return pts[0]
def fit(a, cfgs):
    obs = [(w, t, math.log(val("E1", a, w, t))) for w, t in cfgs]
    lc0 = max(o for _, _, o in obs) + math.log(16)
    loss = lambda q: sum((math.log(pred(q, a, w, t, None)) - o) ** 2 for w, t, o in obs)
    best = None
    for start in ([lc0, lc0 - 3, lc0], [lc0 - 1, lc0 - 6, lc0 - 2], [lc0 + 1, lc0 - 2, lc0 - 4]):
        q = nm(loss, start); l = loss(q)
        if best is None or l < best[0]: best = (l, q)
    return best[1]
loo_err, binding, PARAMS = [], collections.Counter(), {}
for a in APPS:
    for k, (w, t) in enumerate(CFG):
        q = fit(a, CFG[:k] + CFG[k + 1:])
        loo_err.append(abs(pred(q, a, w, t, (w, t)) / val("E1", a, w, t) - 1))
    PARAMS[a] = q = fit(a, CFG)
    terms = [math.exp(q[0]) / (16 * u_T(a, 16)), math.exp(q[1]), math.exp(q[2]) / (16 * 16)]
    binding[(T_OF[a], ("issue/lanes", "bandwidth/fixed", "latency/concurrency")[terms.index(max(terms))])] += 1
loo_err.sort()
p(f" leave-one-configuration-out error, {len(loo_err)} predictions: median {loo_err[len(loo_err)//2]:.1%}, "
  f"90th pct {loo_err[int(.9*len(loo_err))]:.1%}, max {loo_err[-1]:.1%}")
p(" binding term at 16x16, by type:", dict(sorted(binding.items())))
# out-of-sample 1: memory data rate (bandwidth term scales as 800/rate); fitted only at rate 800
errs = []
for a in APPS:
    q = PARAMS[a]
    for rate in (200, 400, 1600):
        for w, t in ((16, 4), (32, 16)):
            m = val(f"M3r{rate}", a, w, t)
            if not m: continue
            qq = [q[0], q[1] + math.log(800 / rate), q[2]]
            errs.append((abs(pred(qq, a, w, t) / m - 1), a, rate, w, t))
errs.sort()
p(f" out of sample, memory data rate 200/400/1600 ({len(errs)} runs): median error {errs[len(errs)//2][0]:.1%}, "
  f"90th pct {errs[int(.9*len(errs))][0]:.1%}; worst {[(f'{e:.0%}', a, r, f'{w}x{t}') for e, a, r, w, t in errs[-3:]]}")
# out of sample 2: K lanes for a 32-thread warp (issue term x 32/K on the ALU/FPU/SFU share), FPU queue pinned
errs = []
for a in APPS:
    q = PARAMS[a]; mix = MIX(a, 16, 32)
    wi, su = val("E1", a, 16, 32, "instrs"), val("E1", a, 16, 32, "simt_util")
    for K in (16, 8, 4):
        m = val(f"L2ln{K}Dq2", a, 16, 32)
        if not m: continue
        # lane-throughput ceiling: the busiest of ALU/FPU/SFU needs (warp instrs x share x active threads) / K cycles
        unit = max(wi * mix.get(u, 0) * su / K for u in ("alu", "fpu", "sfu"))
        errs.append((abs(max(pred(q, a, 16, 32), unit) / m - 1), a, K))
errs.sort()
p(f" out of sample, 32-thread warps on 16/8/4 lanes (adds a lane-throughput ceiling, no refit) ({len(errs)} runs): median error {errs[len(errs)//2][0]:.1%}, "
  f"90th pct {errs[int(.9*len(errs))][0]:.1%}; worst {[(f'{e:.0%}', a, K) for e, a, K in errs[-3:]]}")

# ---------------------------------------------------------------- L4 regret: general-purpose vs domain designs
p("\n=== L4c. General-purpose vs application-specific design (regret over the measured grid)")
DOM = {"GP (A-E equal)": dict(A=.2, B=.2, C=.2, D=.2, E=.2), "ML (A,B)": dict(A=.5, B=.5),
       "graphics (D,B,A)": dict(D=.4, B=.3, A=.3), "scientific (A,B,E)": dict(A=.4, B=.3, E=.3)}
# FPGA area proxy from the Vortex MICRO'21 paper, Table 3 (LUTs): fit LUT = k0 + k1*T + k2*W*T on its 5 points
pts = [(4, 4, 21502), (2, 8, 36361), (8, 2, 16981), (4, 8, 37857), (8, 4, 24485)]
def lsq3(rows):   # normal equations, 3 unknowns
    A = [[sum(r[i] * r[j] for r in rows) for j in range(3)] for i in range(3)]; y = [sum(r[i] * r[3] for r in rows) for i in range(3)]
    for i in range(3):
        for k in range(i + 1, 3):
            m = A[k][i] / A[i][i]; A[k] = [A[k][j] - m * A[i][j] for j in range(3)]; y[k] -= m * y[i]
    x = [0, 0, 0]
    for i in (2, 1, 0): x[i] = (y[i] - sum(A[i][j] * x[j] for j in range(i + 1, 3))) / A[i][i]
    return x
k0, k1, k2 = lsq3([(1, t, w * t, lut) for w, t, lut in pts])
area = lambda w, t: k0 + k1 * t + k2 * w * t
p(f" area proxy (FPGA LUTs, Vortex MICRO'21 Table 3, 5 points): LUT ~ {k0:.0f} + {k1:.0f}*T + {k2:.0f}*W*T "
  f"(fit error {max(abs(area(w,t)/l-1) for w,t,l in pts):.0%}; extrapolated beyond T=8, W*T=32)")
ENV = {"edge (T<=8, W*T<=64)": [c for c in CFG if c[1] <= 8 and c[0] * c[1] <= 64],
       "datacenter (all 15)": CFG, "datacenter, perf per area": CFG}
def perf(a, c, per_area):
    x = 1 / val("E1", a, *c); return x / area(*c) if per_area else x
def scores(cfgs, per_area, apps=APPS):
    best = {a: max(perf(a, c, per_area) for c in cfgs) for a in apps}
    return {c: {a: perf(a, c, per_area) / best[a] for a in apps} for c in cfgs}
def mix_score(sc, wts, apps=APPS):   # geomean of normalized perf; types weighted, apps equal within a type
    by = collections.defaultdict(list)
    for a in apps: by[T_OF[a]].append(math.log(sc[a]))
    tot = sum(wts.values())
    return math.exp(sum(wts[t] / tot * sum(by[t]) / len(by[t]) for t in wts if by[t]))
random.seed(1)
for env, cfgs in ENV.items():
    pa = "per area" in env; S = scores(cfgs, pa)
    p(f"\n [{env}]  candidate configurations: {len(cfgs)}")
    bestD = {}
    for dn, wts in DOM.items():
        rank = sorted(cfgs, key=lambda c: -mix_score(S[c], wts)); bestD[dn] = rank[0]
        p(f"   best for {dn:20s}: {rank[0][0]:>2}w x {rank[0][1]:>2}t  score {mix_score(S[rank[0]], wts):.3f}"
          f"   (runner-up {rank[1][0]}x{rank[1][1]} {mix_score(S[rank[1]], wts):.3f})")
    gp = bestD["GP (A-E equal)"]
    losses = sorted(1 / S[gp][a] for a in APPS)
    p(f"   GP design {gp[0]}x{gp[1]}: per-kernel loss vs each kernel's own best: median {losses[len(losses)//2]:.2f}x, "
      f"90th pct {losses[int(.9*len(losses))]:.2f}x, worst {losses[-1]:.2f}x ({max(APPS, key=lambda a: 1/S[gp][a])})")
    # bootstrap CI of the GP score (resample kernels within each type)
    byt = collections.defaultdict(list)
    for a in APPS: byt[T_OF[a]].append(a)
    bs = []
    for _ in range(2000):
        smp = [random.choice(byt[t]) for t in byt for _ in byt[t]]
        bs.append(math.exp(sum(math.log(S[gp][a]) for a in smp) / len(smp)))
    bs.sort(); p(f"   GP score bootstrap 95% CI (resampling kernels within types): [{bs[50]:.3f}, {bs[1949]:.3f}]")
    # Wilcoxon signed-rank, GP vs runner-up, on per-kernel log ratios (normal approximation)
    ru = sorted(cfgs, key=lambda c: -mix_score(S[c], DOM["GP (A-E equal)"]))[1]
    dif = [math.log(S[gp][a] / S[ru][a]) for a in APPS if abs(S[gp][a] / S[ru][a] - 1) > 1e-9]
    ranks = sorted(range(len(dif)), key=lambda i: abs(dif[i])); rk = [0] * len(dif)
    for r_, i in enumerate(ranks): rk[i] = r_ + 1
    wp = sum(rk[i] for i in range(len(dif)) if dif[i] > 0); n = len(dif)
    mu, sd = n * (n + 1) / 4, math.sqrt(n * (n + 1) * (2 * n + 1) / 24)
    z = (wp - mu) / sd if sd else 0; pv = math.erfc(abs(z) / math.sqrt(2))
    p(f"   Wilcoxon {gp[0]}x{gp[1]} vs runner-up {ru[0]}x{ru[1]}: n={n}, W+={wp:.0f}, z={z:.2f}, two-sided p={pv:.3f}")
    # sensitivity to the type weights: random Dirichlet(1) weights
    wins = collections.Counter()
    for _ in range(2000):
        g = {t: random.expovariate(1) for t in "ABCDE"}
        wins[max(cfgs, key=lambda c: mix_score(S[c], g))] += 1
    p("   argmax under 2000 random type weightings:", {f"{c[0]}x{c[1]}": f"{n/20:.0f}%" for c, n in wins.most_common(4)})
    for dn, wts in DOM.items():
        if dn.startswith("GP"): continue
        d = bestD[dn]
        gen = mix_score(S[gp], wts) / mix_score(S[d], wts)
        spec = mix_score(S[d], DOM["GP (A-E equal)"]) / mix_score(S[gp], DOM["GP (A-E equal)"])
        others = {o: round(mix_score(S[d], w2) / mix_score(S[bestD[o]], w2), 2) for o, w2 in DOM.items() if o not in (dn,) and not o.startswith("GP")}
        p(f"   {dn:20s}: cost of generality {1/gen:.3f}x (GP design on this domain); cost of specialization on the GP mix {1/spec:.3f}x; "
          f"domain design on other domains (fraction of their best): {others}")

# ---------------------------------------------------------------- L5 causes of low parallelism
p("\n=== L5. What limits each kernel (counter signatures at 32w x 16t, the largest configuration), and the cause")
p(" rules: occupancy < 70% -> not enough work (inherent or implementation); lane util < 60% with divergent branches -> divergence;")
p("        lane util < 60% without divergence -> work-group/size shape (implementation); cycles rising from 16x4 to 32x4 with")
p("        dcache miss rate rising -> interference; idle > 30% at full occupancy -> latency or a structure limit; else issue-bound")
for ty in "ABCDE":
    for a in [a for a in APPS if T_OF[a] == ty]:
        b = R[("E1", a, 32, 16, 0)]
        occ = float(b["occupancy"]) / 32; util = float(b["simt_util"]) / 16; idle = float(b["idle_pct"].rstrip("%")) / 100 if b["idle_pct"] else 0
        div = float(b["divergent"] or 0) / max(1.0, float(b["branches"] or 1))
        mr = []
        for w, t in ((4, 4), (16, 4), (32, 16)):
            c4 = PJ.get(("P4", a, w, t, 0), {}).get("core0", {})
            mr.append((float(c4.get("miss_r", 0) or 0) + float(c4.get("miss_w", 0) or 0)) / max(1.0, float(c4.get("reqs", 1) or 1)))
        worse = val("E1", a, 32, 4) > 1.05 * val("E1", a, 16, 4)
        if occ < 0.7: cause = "not enough work (occupancy)"
        elif worse and mr[2] > mr[1] + 0.02: cause = "interference (more warps -> more misses, slower)"
        elif util < 0.6 and div > 0.05: cause = "divergence"
        elif util < 0.6: cause = "work-group / launch shape (implementation)"
        elif idle > 0.3: cause = "latency or a structure limit"
        else: cause = "issue-bound (enough parallelism)"
        p(f"   {ty} {a:15s} occ {occ:4.0%} util {util:4.0%} idle {idle:4.0%} div {div:4.0%} miss 4x4/16x4/32x16 "
          f"{mr[0]:4.0%}/{mr[1]:4.0%}/{mr[2]:4.0%}  -> {cause}")

(ROOT / "report" / "level2_5_results.txt").write_text(out.getvalue())
