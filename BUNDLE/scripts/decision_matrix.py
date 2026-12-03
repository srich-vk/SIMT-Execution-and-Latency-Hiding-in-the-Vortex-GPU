#!/usr/bin/env python3
"""Decision matrix: ideal warps x threads for every combination of the five decisions.
  PPA envelope   : edge (T<=8, W*T<=64, raw speed) | datacenter raw | datacenter per area (FPGA area proxy)
  memory         : dGPU (default data rate 800) | iGPU (4x less bandwidth, data rate 200)
  workload       : general purpose (A-E equal) | ML (A,B) | graphics (D,B,A) | scientific (A,B,E)
  parallelism    : normal | latency not hidden (+400 cycles DRAM latency)
Every cell is measured: the 15-config x 27-kernel grid under each memory / latency scenario (E1, DMi, DMl, DMil).
(A model-based version was tried first and failed its check against existing runs: 35% median error for bandwidth,
495% for latency, so it is not used.) Output: report/decision_matrix.txt"""
import csv, math, pathlib, collections, itertools, io
ROOT = pathlib.Path(__file__).resolve().parent.parent; EXP = ROOT / "experiments"
out = io.StringIO()
def p(*a):
    s = " ".join(str(x) for x in a); print(s); out.write(s + "\n")
TYPE = {"dense": "A", "stencil": "A", "streaming": "B", "irregular": "C", "memlat": "C", "divergent": "D", "sync": "E", "reduction": "E"}
cls = {l.split("\t")[0]: l.split("\t")[2] for l in open(EXP / "apps.tsv") if l.strip() and not l.startswith("app\t")}
R = {}
for f in ("results.csv", "results_l2.csv"):
    for r in csv.DictReader(open(EXP / f)):
        if r["status"] == "PASS" and r["cycles"]: R[(r["exp"], r["app"], int(r["warps"]), int(r["threads"]), int(r["latency"]))] = r
val = lambda e, a, w, t, k="cycles", lat=0: float(R[(e, a, w, t, lat)][k]) if (e, a, w, t, lat) in R and R[(e, a, w, t, lat)][k] else None
CFG = [(1, 16), (2, 16), (4, 4), (4, 8), (4, 16), (4, 32), (8, 4), (8, 16), (16, 2), (16, 4), (16, 8), (16, 16), (16, 32), (32, 4), (32, 16)]
APPS = sorted(a for a in cls if all(val("E1", a, w, t) for w, t in CFG))
TT = {a: TYPE[cls[a]] for a in APPS}

# ---- measured scenario cycles (experiments/results_dm.csv): DMi = data rate 200, DMl = +400 latency, DMil = both
for r in csv.DictReader(open(EXP / "results_dm.csv")):
    if r["status"] == "PASS" and r["cycles"]: R[(r["exp"], r["app"], int(r["warps"]), int(r["threads"]), int(r["latency"]))] = r
SCEN = {(1.0, 0): ("E1", 0), (4.0, 0): ("DMi", 0), (1.0, 400): ("DMl", 400), (4.0, 400): ("DMil", 400)}
def cycles(a, w, t, bw, lat):
    e, l = SCEN[(bw, lat)]; return val(e, a, w, t, lat=l)
missing = [(e, a, w, t) for (e, l) in SCEN.values() for a in APPS for w, t in CFG if not val(e, a, w, t, lat=l)]
p(f"missing measured points: {len(missing)}", missing[:10])

# ---- the matrix
area = lambda w, t: 7684 + 3312 * t + 113 * w * t
ENV = {"edge": ([c for c in CFG if c[1] <= 8 and c[0] * c[1] <= 64], False), "datacenter, raw": (CFG, False), "datacenter, per area": (CFG, True)}
MEM = {"dGPU": 1.0, "iGPU": 4.0}
WL = {"general purpose": dict(A=.2, B=.2, C=.2, D=.2, E=.2), "ML": dict(A=.5, B=.5), "graphics": dict(D=.4, B=.3, A=.3), "scientific": dict(A=.4, B=.3, E=.3)}
PAR = {"normal": 0, "latency not hidden": 400}
rows = []
for (en, (cfgs, pa)), mn, wn, pn in itertools.product(ENV.items(), MEM, WL, PAR):
    cyc = {(a, c): cycles(a, *c, MEM[mn], PAR[pn]) for a in APPS for c in cfgs}
    if any(x is None for x in cyc.values()): p(f'skip {en} {mn} {wn} {pn}: missing runs'); continue
    pf = lambda a, c: 1 / cyc[(a, c)] / (area(*c) if pa else 1)
    best = {a: max(pf(a, c) for c in cfgs) for a in APPS}
    def score(c, wts):
        by = collections.defaultdict(list)
        for a in APPS: by[TT[a]].append(math.log(pf(a, c) / best[a]))
        tot = sum(wts.values()); return math.exp(sum(wts[k] / tot * sum(by[k]) / len(by[k]) for k in wts))
    rk = sorted(cfgs, key=lambda c: -score(c, WL[wn]))
    gp = max(cfgs, key=lambda c: score(c, WL["general purpose"]))
    measured = True
    rows.append((en, mn, wn, pn, rk[0], score(rk[0], WL[wn]), rk[1], score(rk[1], WL[wn]), score(rk[0], WL[wn]) / score(gp, WL[wn]), measured))
p(f"\n{'envelope':22s} {'memory':5s} {'workload':16s} {'parallelism':19s} ideal   score  runner-up      vs GP design  source")
for en, mn, wn, pn, b, s, r2, s2, g, m in rows:
    p(f"{en:22s} {mn:5s} {wn:16s} {pn:19s} {b[0]:>2}x{b[1]:<3}  {s:.3f}  {r2[0]:>2}x{r2[1]:<3} {s2:.3f}   {'-' if wn == 'general purpose' else f'+{(g-1)*100:.1f}%':>6}       {'measured' if m else 'model'}")
(ROOT / "report" / "decision_matrix.txt").write_text(out.getvalue())
import json; (ROOT / "report" / "decision_matrix.json").write_text(json.dumps([dict(envelope=r[0], memory=r[1], workload=r[2], parallelism=r[3], ideal=f"{r[4][0]}x{r[4][1]}", score=round(r[5], 3), runner_up=f"{r[6][0]}x{r[6][1]}", runner_up_score=round(r[7], 3), gain_over_gp=round(r[8] - 1, 4), measured=r[9]) for r in rows], indent=1))
