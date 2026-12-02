#!/usr/bin/env python3
"""Figures for the SimX results report.
Usage: python3 scripts/make_figures.py experiments/results.csv experiments/results_e4.csv report/figures
Reads the sweep CSVs written by experiments/run_sweep.sh; writes SVG figures.
"""
import csv, sys, pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R1, R4, OUT = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
OUT.mkdir(parents=True, exist_ok=True)
rows = [r for r in csv.DictReader(open(R1)) if r["status"] == "PASS"] + \
       [r for r in csv.DictReader(open(R4)) if r["status"] == "PASS"]
for r in rows:
    for k in ("warps", "threads", "latency", "cycles"): r[k] = int(r[k])
    for k in ("idle_pct", "occupancy", "simt_util", "load_lat", "stall_scrb_pct", "stall_lsu_pct"):
        r[k] = float(r[k])

# fixed categorical order (dataviz reference palette, light), one hue per kernel, never re-assigned
COL = {"vecadd": "#257de0", "sgemm": "#f47230", "sgemv": "#00b894", "diverge": "#f2a600",
       "diverge_loop": "#ee7fac", "diverge_large": "#008a17"}
MK = {"vecadd": "o", "sgemm": "s", "sgemv": "^", "diverge": "D", "diverge_loop": "v", "diverge_large": "P"}
INK, MUTE, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#bbbbbb",
                     "axes.labelcolor": INK, "xtick.color": MUTE, "ytick.color": MUTE,
                     "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "none"})

def sel(**kw):
    return sorted([r for r in rows if all(r[k] == v for k, v in kw.items())],
                  key=lambda r: (r["warps"], r["threads"], r["latency"]))

def ax_base(ax, xlabel, ylabel, xs):
    ax.set_xscale("log", base=2); ax.set_xticks(xs); ax.set_xticklabels([str(x) for x in xs])
    ax.minorticks_off(); ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
    ax.set_xlabel(xlabel); ax.set_ylabel(ylabel)

def label_end(ax, x, y, text, color_dy=0):
    ax.annotate(text, (x, y), xytext=(6, color_dy), textcoords="offset points", va="center",
                fontsize=9, color=INK)

def end_labels(ax, items, min_pt=11.5):
    """items: list of (x, y, text). Places labels right of the last point, nudged apart vertically."""
    fig = ax.figure; fig.tight_layout(); fig.canvas.draw()
    min_px = min_pt * fig.dpi / 72
    pts = sorted(((ax.transData.transform((x, y))[1], x, y, t) for x, y, t in items))
    placed = []
    for py, x, y, t in pts:
        if placed and py - placed[-1] < min_px: py = placed[-1] + min_px
        placed.append(py)
        dy = py - ax.transData.transform((x, y))[1]
        ax.annotate(t, (x, y), xytext=(6, dy * 72 / fig.dpi), textcoords="offset points", va="center", fontsize=9, color=INK)

def save(fig, name, relayout=True):
    if relayout: fig.tight_layout()
    fig.savefig(OUT / name); plt.close(fig)

E1K = ["vecadd", "sgemm", "sgemv", "diverge"]

# F1: speedup over 1 warp vs resident warps (E1, threads fixed), ideal line, one panel per thread count
for T in (4, 16):
    fig, ax = plt.subplots(figsize=(6.4, 3.9))
    xs = [1, 2, 4, 8, 16, 32]
    ax.plot(xs, xs, ls="--", lw=1.2, color=MUTE); label_end(ax, 32, 32, "ideal (linear)")
    offs = {"vecadd": 0, "sgemm": 0, "sgemv": 0, "diverge": 0}
    ends = []
    for k in E1K:
        L = sel(exp="E1", app=k, threads=T)
        if not L or L[0]["warps"] != 1: continue
        base = L[0]["cycles"]
        x = [r["warps"] for r in L]; y = [base / r["cycles"] for r in L]
        ax.plot(x, y, lw=2, color=COL[k], marker=MK[k], ms=6, mec="white", mew=1, label=k)
        ends.append((x[-1], y[-1], k))
    ax_base(ax, "resident warps per core", "speedup over 1 warp", xs)
    ax.set_yscale("log", base=2); ax.set_yticks([1, 2, 4, 8, 16, 32]); ax.set_yticklabels(["1", "2", "4", "8", "16", "32"])
    ax.set_xlim(0.85, 60)
    ax.set_title(f"Speedup from more warps (threads per warp = {T}, issue width 1)", fontsize=11, color=INK, loc="left")
    end_labels(ax, ends)
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    save(fig, f"f1_speedup_vs_warps_t{T}.svg", relayout=False)

# F2: scheduler idle % vs warps (threads 4)
fig, ax = plt.subplots(figsize=(6.4, 3.6))
xs = [1, 2, 4, 8, 16, 32]
for k in E1K:
    L = sel(exp="E1", app=k, threads=4)
    ax.plot([r["warps"] for r in L], [r["idle_pct"] for r in L], lw=2, color=COL[k], marker=MK[k], ms=6, mec="white", mew=1, label=k)
ax_base(ax, "resident warps per core", "scheduler idle (% of cycles)", xs); ax.set_ylim(0, 100); ax.set_xlim(0.85, 40)
ax.set_title("Cycles with no warp ready to issue (threads per warp = 4)", fontsize=11, color=INK, loc="left")
ax.legend(frameon=False, fontsize=9)
save(fig, "f2_idle_vs_warps.svg")

# F3: speedup over 2 threads vs threads per warp (warps 4 and 16), small multiples
fig, axs = plt.subplots(1, 2, figsize=(8.2, 3.5), sharey=True)
xs = [2, 4, 8, 16, 32]
for ax, W in zip(axs, (4, 16)):
    ax.plot(xs, [x / 2 for x in xs], ls="--", lw=1.2, color=MUTE)
    for k in E1K:
        L = sel(exp="E1", app=k, warps=W)
        if not L or L[0]["threads"] != 2: continue
        b = L[0]["cycles"]
        ax.plot([r["threads"] for r in L], [b / r["cycles"] for r in L], lw=2, color=COL[k], marker=MK[k], ms=6, mec="white", mew=1, label=k)
    ax_base(ax, "threads per warp", "speedup over 2 threads" if W == 4 else "", xs)
    ax.set_yscale("log", base=2); ax.set_yticks([0.5, 1, 2, 4, 8, 16]); ax.set_yticklabels(["0.5", "1", "2", "4", "8", "16"])
    ax.set_title(f"{W} warps", fontsize=10, color=INK, loc="left")
axs[0].legend(frameon=False, fontsize=9, loc="upper left")
axs[1].annotate("dashed = ideal", (32, 16), xytext=(-70, 0), textcoords="offset points", fontsize=9, color=MUTE)
fig.suptitle("Speedup from wider warps (fixed total work, issue width 1)", fontsize=11, color=INK, x=0.01, ha="left")
save(fig, "f3_speedup_vs_threads.svg")

# F4: sgemv average load latency vs threads per warp, one line per warp count (sequential single hue)
fig, ax = plt.subplots(figsize=(6.4, 3.6))
lab = []
seq = {1: "#a9cdf4", 4: "#5c9fe8", 8: "#257de0", 16: "#1a5aa3", 32: "#0f3866"}
for W in (1, 4, 8, 16, 32):
    L = sel(exp="E1", app="sgemv", warps=W)
    if not L: continue
    ax.plot([r["threads"] for r in L], [r["load_lat"] for r in L], lw=2, color=seq[W], marker="o", ms=5, mec="white", mew=1)
    lab.append((L[-1]["threads"], L[-1]["load_lat"], f"{W} warp{'s' if W > 1 else ''}"))
ax_base(ax, "threads per warp", "average load latency (cycles)", [2, 4, 8, 16, 32]); ax.set_xlim(1.8, 55)
ax.set_title("sgemv: load latency rises with threads x warps in flight", fontsize=11, color=INK, loc="left")
end_labels(ax, lab)
save(fig, "f4_sgemv_load_latency.svg", relayout=False)

# F5: E2 added DRAM latency: speedup over 1 warp, small multiples per kernel, sequential by latency
lat_col = {0: "#a9cdf4", 100: "#5c9fe8", 200: "#1a5aa3", 400: "#0f3866"}
kern = ["vecadd", "sgemv", "sgemm"]
fig, axs = plt.subplots(1, 3, figsize=(9.0, 3.4), sharey=True)
xs = [1, 2, 4, 8, 16]
for ax, k in zip(axs, kern):
    ax.plot(xs, xs, ls="--", lw=1.2, color=MUTE)
    for lat in (0, 100, 200, 400):
        L = [r for r in sel(app=k, threads=4, latency=lat) if r["exp"] in ("E1", "E2") and r["warps"] <= 16]
        L = sorted({r["warps"]: r for r in L}.values(), key=lambda r: r["warps"])
        if not L or L[0]["warps"] != 1: continue
        b = L[0]["cycles"]
        ax.plot([r["warps"] for r in L], [b / r["cycles"] for r in L], lw=2, color=lat_col[lat], marker="o", ms=5, mec="white", mew=1, label=f"+{lat} cycles")
    ax_base(ax, "resident warps per core", "speedup over 1 warp" if k == "vecadd" else "", xs)
    ax.set_yscale("log", base=2); ax.set_yticks([1, 2, 4, 8, 16]); ax.set_yticklabels(["1", "2", "4", "8", "16"])
    ax.set_title(k, fontsize=10, color=INK, loc="left")
axs[0].legend(frameon=False, fontsize=8.5, title="added DRAM latency", title_fontsize=8.5, loc="upper left")
fig.suptitle("Warp scaling under added memory latency (threads per warp = 4)", fontsize=11, color=INK, x=0.01, ha="left")
save(fig, "f5_latency_scaling.svg")

# F6: E4 divergence: lane utilization and speedup vs threads per warp (warps = 4)
fig, axs = plt.subplots(1, 2, figsize=(8.2, 3.5))
xs = [2, 4, 8, 16, 32]
for k in ("vecadd", "diverge_loop", "diverge_large"):
    L = sel(exp="E4" if k != "vecadd" else "E1", app=k, warps=4)
    if not L: continue
    axs[0].plot([r["threads"] for r in L], [100 * r["simt_util"] / r["threads"] for r in L], lw=2, color=COL[k], marker=MK[k], ms=6, mec="white", mew=1, label=k)
    b = L[0]["cycles"]
    axs[1].plot([r["threads"] for r in L], [b / r["cycles"] for r in L], lw=2, color=COL[k], marker=MK[k], ms=6, mec="white", mew=1, label=k)
axs[1].plot(xs, [x / 2 for x in xs], ls="--", lw=1.2, color=MUTE)
ax_base(axs[0], "threads per warp", "active lanes per issued instruction (%)", xs); axs[0].set_ylim(0, 105)
ax_base(axs[1], "threads per warp", "speedup over 2 threads", xs)
axs[1].set_yscale("log", base=2); axs[1].set_yticks([1, 2, 4, 8, 16]); axs[1].set_yticklabels(["1", "2", "4", "8", "16"])
axs[0].set_title("Lane utilization", fontsize=10, color=INK, loc="left"); axs[1].set_title("Speedup (dashed = ideal)", fontsize=10, color=INK, loc="left")
axs[0].legend(frameon=False, fontsize=9, loc="lower left")
fig.suptitle("Divergent kernels vs a non-divergent control (warps = 4, fixed total work)", fontsize=11, color=INK, x=0.01, ha="left")
save(fig, "f6_divergence_threads.svg")
print("figures written to", OUT)
