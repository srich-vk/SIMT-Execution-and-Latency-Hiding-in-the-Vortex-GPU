#!/usr/bin/env python3
"""Figures for report/slides/ (plain style, one accent colour). Every value comes from experiments/results.csv
and experiments/results_l2.csv. Usage: <ana python> scripts/slide_figs.py"""
import csv, math, pathlib, collections
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = pathlib.Path(__file__).resolve().parent.parent
EXP, OUT = ROOT / "experiments", ROOT / "report" / "slides" / "figs"
OUT.mkdir(parents=True, exist_ok=True)
R = {}
for f in ("results.csv", "results_l2.csv"):
    for r in csv.DictReader(open(EXP / f)):
        if r["status"] == "PASS" and r["cycles"]:
            R[(r["exp"], r["app"], int(r["warps"]), int(r["threads"]), int(r["latency"]))] = r
v = lambda e, a, w, t, k="cycles", lat=0: float(R[(e, a, w, t, lat)][k]) if (e, a, w, t, lat) in R and R[(e, a, w, t, lat)][k] else None
cls = {l.split("\t")[0]: l.split("\t")[2] for l in open(EXP / "apps.tsv") if l.strip() and not l.startswith("app\t")}
ACC, GREY, DARK = "#c0392b", "#b8b8b8", "#222222"
plt.rcParams.update({"font.size": 13, "axes.spines.top": False, "axes.spines.right": False, "font.family": "DejaVu Sans",
                     "axes.edgecolor": DARK, "axes.labelcolor": DARK, "xtick.color": DARK, "ytick.color": DARK})
def save(fig, name):
    fig.tight_layout(); fig.savefig(OUT / f"{name}.pdf"); fig.savefig(OUT / f"{name}.png", dpi=110); plt.close(fig)

# 1. idle vs warps (4 threads): the warp scheduler turns more warps into fewer idle cycles
fig, ax = plt.subplots(figsize=(5.00, 2.80)); W = [1, 2, 4, 8, 16, 32]
for a, c, lw in (("sgemm", ACC, 2.5), ("conv3", DARK, 1.8), ("vecadd", "#555555", 1.8), ("mstress", "#888888", 1.8)):
    ys = [float(R[("E1", a, w, 4, 0)]["idle_pct"].rstrip("%")) for w in W]
    ax.plot(W, ys, "o-", color=c, lw=lw)
    if a in ("sgemm", "mstress"): ax.annotate("sgemm, conv3, vecadd" if a == "sgemm" else a, (W[-1], ys[-1]), xytext=(6, 0), textcoords="offset points", va="center", fontsize=11, color=DARK)
ax.set_xscale("log", base=2); ax.set_xticks(W); ax.set_xticklabels(W); ax.set_ylim(0, 100)
ax.set_xlabel("warps per core (4 threads each)"); ax.set_ylabel("idle cycles (%)"); ax.set_xlim(0.8, 150)
save(fig, "idle_vs_warps")

# 2. 32-thread warp on fewer lanes (FPU queue pinned), 16 warps
fig, ax = plt.subplots(figsize=(5.00, 2.90)); K = [32, 16, 8, 4]
apps = sorted({k[1] for k in R if k[0] == "L2ln4Dq2"})
for a in apps:
    ys = [1.0] + [v(f"L2ln{k}Dq2", a, 16, 32) / v("E1", a, 16, 32) for k in K[1:]]
    hl = a in ("madmax", "mixfu", "mstress", "sgemv", "arith")
    ax.plot(K, ys, "-", color=ACC if a in ("madmax", "mixfu") else (DARK if hl else GREY), lw=2.2 if hl else 1, zorder=3 if hl else 1)
    off = {"madmax": 0, "arith": 8, "sgemv": -2, "mstress": -9}
    if a in off: ax.annotate("madmax, mixfu" if a == "madmax" else a, (4, ys[-1]), xytext=(6, off[a]), textcoords="offset points",
                             va="center", fontsize=11, color=ACC if a == "madmax" else DARK)
ax.plot(K, [32 / k for k in K], "--", color=DARK, lw=1); ax.annotate("lanes lost (32/K)", (8, 4), xytext=(-8, 8), textcoords="offset points", ha="right", fontsize=11)
ax.set_xscale("log", base=2); ax.set_yscale("log", base=2); ax.invert_xaxis(); ax.set_xticks(K); ax.set_xticklabels(K)
ax.set_yticks([1, 2, 4, 8]); ax.set_yticklabels(["1x", "2x", "4x", "8x"]); ax.set_xlim(34, 2.6)
ax.set_xlabel("lanes (physical ALUs) for a 32-thread warp"); ax.set_ylabel("slowdown vs 32 lanes")
save(fig, "lanes")

# 3. same 16 lanes as cores x threads
sel = ["madmax", "sort", "relu", "sgemv", "mstress", "raycast", "arith", "dotproduct", "async_barrier", "sgemmx"]
splits = ["1x16", "2x8", "4x4", "8x2"]
fig, ax = plt.subplots(figsize=(7.40, 3.40)); bw = 0.2
for i, s in enumerate(splits):
    ys = [v(f"L2c{s}D", a, 8, int(s.split("x")[1])) / v("L2c1x16D", a, 8, 16) for a in sel]
    ax.bar([j + (i - 1.5) * bw for j in range(len(sel))], ys, bw, color=[GREY, "#888888", "#555555", ACC][i], label=s.replace("x", " core x ") + " thr")
ax.axhline(1, color=DARK, lw=0.8); ax.set_xticks(range(len(sel))); ax.set_xticklabels(sel, rotation=30, ha="right", fontsize=11)
ax.set_ylabel("cycles vs 1 core x 16"); ax.legend(frameon=False, fontsize=10, ncol=4, loc="upper left", columnspacing=1.0, handlelength=1.2); ax.set_ylim(0, 1.5)
save(fig, "cores_split")

# 4. memory data rate at two parallelism levels
fig, axs = plt.subplots(1, 2, figsize=(7.60, 3.30), sharey=True); rates = [200, 400, 800, 1600]
for ax, (w, t) in zip(axs, ((16, 4), (32, 16))):
    for a in sorted({k[1] for k in R if k[0] == "M3r200"}):
        b = v("E1", a, w, t)
        if not b: continue
        ys = [v(f"M3r{r}", a, w, t) / b if r != 800 else 1.0 for r in rates]
        hl = a in ("mstress", "sgemv", "arith", "jacobi")
        ax.plot(rates, ys, "-", color=(ACC if a == "mstress" else DARK) if hl else GREY, lw=2 if hl else 1, zorder=3 if hl else 1)
        dy = {"arith": 9, "sgemv": 0, "jacobi": -9}.get(a, 0) if w == 32 else 0
        if hl and ys[0] > 1.1: ax.annotate(a, (200, ys[0]), xytext=(-6, dy), textcoords="offset points", ha="right", va="center", fontsize=10)
    ax.set_xscale("log", base=2); ax.set_xticks(rates); ax.set_xticklabels(rates); ax.set_title(f"{w} warps x {t} threads", fontsize=12)
    ax.set_xlabel("data rate (800 = default)"); ax.set_xlim(70, 1900)
axs[0].set_ylabel("cycles vs default")
save(fig, "memory_rate")

# 5. lane utilization vs warp width at 128 threads
fig, ax = plt.subplots(figsize=(6.40, 3.40)); cf = [(32, 4), (16, 8), (8, 16), (4, 32)]
lab = {"sgemm": ("sgemm", "#888888", 0), "raycast": ("raycast (divergence)", ACC, -2), "ocl_bfs": ("ocl_bfs (divergence)", ACC, 10),
       "diverge_large": ("diverge_large", DARK, 0), "async_barrier": ("async_barrier (16-thread groups)", "#555555", 6),
       "ocl_cfd": ("ocl_cfd (16-thread groups)", "#555555", -14)}
for a, (txt, c, dy) in lab.items():
    ys = [100 * v("E1", a, w, t, "simt_util") / t for w, t in cf]
    ax.plot([t for _, t in cf], ys, "o-", color=c, lw=1.8); ax.annotate(txt, (32, ys[-1]), xytext=(6, dy), textcoords="offset points", va="center", fontsize=10, color=c)
ax.set_xscale("log", base=2); ax.set_xticks([4, 8, 16, 32]); ax.set_xticklabels([4, 8, 16, 32]); ax.set_ylim(0, 105); ax.set_xlim(3.5, 70)
ax.set_xlabel("threads per warp (128 threads in total)"); ax.set_ylabel("active lanes (%)")
save(fig, "width_util")

# 6. compiler if-conversion (Zicond) on vs off
ch = []
for a in sorted({k[1] for k in R if k[0] == "L2pzD"}):
    r1, r2 = v("L2pzD", a, 8, 16) / v("E1", a, 8, 16), v("L2pzD", a, 16, 4) / v("E1", a, 16, 4)
    if abs(r1 - 1) > 1e-9 or abs(r2 - 1) > 1e-9: ch.append((a, r1, r2))
ch.sort(key=lambda x: x[2])
fig, ax = plt.subplots(figsize=(5.00, 2.70)); y = range(len(ch))
ax.barh([i + 0.2 for i in y], [x[1] for x in ch], 0.38, color=GREY, label="8 warps x 16")
ax.barh([i - 0.2 for i in y], [x[2] for x in ch], 0.38, color=ACC, label="16 warps x 4")
ax.axvline(1, color=DARK, lw=0.8); ax.set_yticks(list(y)); ax.set_yticklabels([x[0] for x in ch], fontsize=11)
ax.set_xlabel("cycles: if-conversion off / on")
ax.set_title("> 1: if-conversion helped", fontsize=11, loc="right"); ax.set_xlim(0.8, 1.3)
ax.legend(frameon=False, fontsize=10, loc="lower right")
save(fig, "compiler")
print("figures:", sorted(p.name for p in OUT.iterdir()))

# 7. envelope: geomean performance vs area proxy for the 15 single-core configurations
CFG = [(1, 16), (2, 16), (4, 4), (4, 8), (4, 16), (4, 32), (8, 4), (8, 16), (16, 2), (16, 4), (16, 8), (16, 16), (16, 32), (32, 4), (32, 16)]
apps7 = sorted(a for a in cls if all(v("E1", a, w, t) for w, t in CFG))
area = lambda w, t: 7684 + 3312 * t + 113 * w * t      # fit printed by scripts/l2_analysis.py (Vortex MICRO'21 Table 3)
best = {a: min(v("E1", a, w, t) for w, t in CFG) for a in apps7}
fig, ax = plt.subplots(figsize=(5.80, 3.20))
for w, t in CFG:
    g = math.exp(sum(math.log(best[a] / v("E1", a, w, t)) for a in apps7) / len(apps7))
    edge = t <= 8 and w * t <= 64
    ax.plot(area(w, t) / 1000, g, "o", color=ACC if edge else DARK, ms=7)
    off = {(16, 2): (0, -15), (4, 4): (0, -15), (8, 4): (-4, 9), (16, 4): (4, 9), (32, 4): (6, -13), (4, 8): (7, -2), (16, 16): (-10, 8), (32, 16): (6, 4), (16, 32): (-10, -14)}.get((w, t), (5, -3))
    ax.annotate(f"{w}x{t}", (area(w, t) / 1000, g), xytext=off, textcoords="offset points", fontsize=9, ha="right" if off[0] < 0 else ("center" if off[0] == 0 else "left"))
ax.set_xscale("log"); ax.set_xlabel("chip size (thousand FPGA LUTs, Vortex paper)"); ax.set_ylabel("fraction of each kernel's\nfastest speed (average)")
ax.text(0.02, 0.95, "red = inside the edge budget\n(<= 8 lanes, <= 64 threads)", transform=ax.transAxes, fontsize=10, color=ACC, va="top")
ax.set_xticks([10, 20, 50, 100, 150]); ax.set_xticklabels([10, 20, 50, 100, 150]); ax.set_ylim(0, 1.05)
save(fig, "envelope")

# 8. application specific vs general purpose: score of every configuration for each type and domain
TYPE = {"dense": "A", "stencil": "A", "streaming": "B", "irregular": "C", "memlat": "C", "divergent": "D", "sync": "E", "reduction": "E"}
TT = {a: TYPE[cls[a]] for a in apps7}
ROWS = [("A dense", {"A": 1}), ("B streaming", {"B": 1}), ("C irregular", {"C": 1}), ("D divergent", {"D": 1}), ("E sync", {"E": 1}),
        ("ML (A, B)", {"A": .5, "B": .5}), ("graphics (D, B, A)", {"D": .4, "B": .3, "A": .3}), ("scientific (A, B, E)", {"A": .4, "B": .3, "E": .3}),
        ("general purpose", {t: .2 for t in "ABCDE"})]
def grid(cfgs, per_area):
    pf = lambda a, c: (1 / v("E1", a, *c)) / (area(*c) if per_area else 1)
    best = {a: max(pf(a, c) for c in cfgs) for a in apps7}
    out = []
    for _, wts in ROWS:
        row = []
        for c in cfgs:
            by = collections.defaultdict(list)
            for a in apps7: by[TT[a]].append(math.log(pf(a, c) / best[a]))
            tot = sum(wts.values()); row.append(math.exp(sum(wts[t] / tot * sum(by[t]) / len(by[t]) for t in wts)))
        out.append(row)
    return out
edge_c = [c for c in sorted(CFG, key=lambda c: area(*c)) if c[1] <= 8 and c[0] * c[1] <= 64]
dc_c = sorted(CFG, key=lambda c: area(*c))
fig, axs = plt.subplots(1, 2, figsize=(10.5, 3.9), gridspec_kw={"width_ratios": [len(edge_c) + 1.5, len(dc_c)]})
from matplotlib.colors import LinearSegmentedColormap
cmap = LinearSegmentedColormap.from_list("w2r", ["#ffffff", "#f2c4bd", ACC])
for ax, cfgs, pa, ttl in ((axs[0], edge_c, False, "edge budget (perf)"), (axs[1], dc_c, True, "datacenter (perf per area)")):
    g = grid(cfgs, pa)
    ax.imshow(g, cmap=cmap, vmin=0.4, vmax=1.0, aspect="auto")
    for i, row in enumerate(g):
        j = max(range(len(row)), key=lambda k: row[k])
        ax.text(j, i, f"{row[j]:.2f}", ha="center", va="center", fontsize=8.5, color="white", fontweight="bold")
        ax.add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, fill=False, ec=DARK, lw=1.4))
    ax.set_xticks(range(len(cfgs))); ax.set_xticklabels([f"{w}x{t}" for w, t in cfgs], rotation=60, fontsize=9)
    ax.set_yticks(range(len(ROWS))); ax.set_yticklabels([r[0] for r in ROWS] if ax is axs[0] else [], fontsize=10)
    ax.axhline(4.5, color=DARK, lw=1); ax.axhline(7.5, color=DARK, lw=1)
    ax.set_title(ttl, fontsize=11); ax.set_xlabel("warps x threads", fontsize=10)
    for s in ax.spines.values(): s.set_visible(False)
save(fig, "app_specific")
