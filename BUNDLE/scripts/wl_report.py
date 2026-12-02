#!/usr/bin/env python3
"""Build report/simx_workloads.{html,pdf}, its figures, and the measurement evidence items M-011+.
Usage (bundle root, analysis env with matplotlib + weasyprint):
    python scripts/wl_report.py
Every number is computed from experiments/results.csv via scripts/wl_data.py."""
import sys, json, html, math, pathlib, statistics, collections
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from wl_data import *
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = ROOT / "report"; FIG = OUT / "figures_wl"; FIG.mkdir(parents=True, exist_ok=True)
db = DB()
APPS = db.sweep_apps()
M = {a: app_metrics(db, a) for a in APPS}
for a in APPS: M[a]["limits"] = classify(M[a])

INK, MUTE, GRID = "#191919", "#666666", "#e6e6e6"
CCOL = {"streaming": "#257de0", "dense": "#f47230", "memlat": "#6a4ce2", "irregular": "#ec4647",
        "stencil": "#00b894", "reduction": "#f2a600", "divergent": "#ee7fac", "sync": "#008a17"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": "#bbbbbb",
                     "axes.labelcolor": INK, "xtick.color": MUTE, "ytick.color": MUTE,
                     "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "none"})
ORDER = sorted(APPS, key=lambda a: (CLASS_ORDER.index(M[a]["class"]) if M[a]["class"] in CLASS_ORDER else 99, a))


def logax(ax, xs, ys=None):
    ax.set_xscale("log", base=2); ax.set_xticks(xs); ax.set_xticklabels([str(x) for x in xs]); ax.minorticks_off()
    ax.grid(axis="y", color=GRID, lw=0.7); ax.set_axisbelow(True)
    if ys:
        ax.set_yscale("log", base=2); ax.set_yticks(ys); ax.set_yticklabels([str(y) for y in ys]); ax.minorticks_off()


def small_multiples(name, xs, series_fn, ideal_fn, title, xlabel, ylabel, ys):
    n = len(ORDER); cols = 6; rows = math.ceil(n / cols)
    fig, axs = plt.subplots(rows, cols, figsize=(cols * 1.75, rows * 1.55), sharex=True, sharey=True)
    for i, ax in enumerate(axs.flat):
        if i >= n: ax.axis("off"); continue
        a = ORDER[i]; col = CCOL.get(M[a]["class"], MUTE)
        ax.plot(xs, [ideal_fn(x) for x in xs], ls="--", lw=0.8, color=MUTE)
        for (lab, pts, style) in series_fn(a):
            if pts:
                ax.plot([p[0] for p in pts], [p[1] for p in pts], style, lw=1.5, ms=3, color=col, mec="white", mew=0.5, label=lab)
        logax(ax, xs, ys)
        ax.set_title(a, fontsize=8, color=INK, loc="left", pad=2)
        ax.text(0.98, 0.04, M[a]["class"], transform=ax.transAxes, ha="right", fontsize=6.5, color=col)
    for ax in axs[-1]: ax.set_xlabel(xlabel)
    for ax in axs[:, 0]: ax.set_ylabel(ylabel)
    fig.suptitle(title, fontsize=10, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.97)); fig.savefig(FIG / name); fig.savefig(FIG / name.replace(".svg", ".png"), dpi=150); plt.close(fig)


def warp_series(a):
    out = []
    for t, style in ((4, "-o"), (16, "--s")):
        rows = {w: db.e1(a, w, t) for w in WARPS}
        base = rows[1]["cycles"] if rows[1] else None
        if base is None:  # apps that cannot run 1 warp at this T: no speedup-over-1-warp curve
            continue
        out.append((f"t={t}", [(w, base / r["cycles"]) for w, r in rows.items() if r], style))
    return out


def thread_series(a):
    out = []
    for w, style in ((4, "-o"), (16, "--s")):
        rows = {t: db.e1(a, w, t) for t in THREADS}
        base = rows[2]["cycles"] if rows[2] else None
        if base is None: continue
        out.append((f"w={w}", [(t, base / r["cycles"]) for t, r in rows.items() if r], style))
    return out


small_multiples("wl_warps.svg", list(WARPS), warp_series, lambda x: x,
                "Speedup over 1 warp vs resident warps (solid/circles: 4 threads per warp; dashed/squares: 16; grey dashed: linear). Issue width 1.",
                "warps", "speedup", [1, 2, 4, 8, 16, 32])
small_multiples("wl_threads.svg", list(THREADS), thread_series, lambda x: x / 2,
                "Speedup over 2 threads vs threads per warp (solid/circles: 4 warps; dashed/squares: 16 warps; grey dashed: linear). Fixed total work.",
                "threads per warp", "speedup", [0.5, 1, 2, 4, 8, 16])

# idle vs warps, small multiples
def idle_series(a):
    out = []
    for t, style in ((4, "-o"), (16, "--s")):
        pts = [(w, db.e1(a, w, t)["idle_pct"]) for w in WARPS if db.e1(a, w, t)]
        out.append((f"t={t}", pts, style))
    return out
n = len(ORDER); cols = 6; rows_ = math.ceil(n / cols)
fig, axs = plt.subplots(rows_, cols, figsize=(cols * 1.75, rows_ * 1.45), sharex=True, sharey=True)
for i, ax in enumerate(axs.flat):
    if i >= n: ax.axis("off"); continue
    a = ORDER[i]; col = CCOL.get(M[a]["class"], MUTE)
    for lab, pts, style in idle_series(a):
        if pts: ax.plot([p[0] for p in pts], [p[1] for p in pts], style, lw=1.4, ms=3, color=col, mec="white", mew=0.5)
    logax(ax, list(WARPS)); ax.set_ylim(0, 100); ax.set_title(a, fontsize=8, loc="left", pad=2)
for ax in axs[-1]: ax.set_xlabel("warps")
for ax in axs[:, 0]: ax.set_ylabel("idle %")
fig.suptitle("Scheduler idle (% of cycles with no ready warp) vs warps (solid: 4 threads per warp; dashed: 16)", fontsize=10, x=0.01, ha="left")
fig.tight_layout(rect=(0, 0, 1, 0.97)); fig.savefig(FIG / "wl_idle.svg"); fig.savefig(FIG / "wl_idle.svg".replace(".svg", ".png"), dpi=150); plt.close(fig)

# ---------------- Phase 3: latency (L1, L1p) ----------------
L1APPS = ["chase.cold", "vecadd", "sgemm", "sgemv", "conv3", "mstress"]
LATS = (0, 100, 200, 400)
def lat_row(app, w, lat, pinned=False):
    if pinned: return db.g("L1p", app, w, 4, lat)
    return db.e1(app, w, 4) if lat == 0 else db.g("E2", app, w, 4, lat)
lat_sat = {}
fig, axs = plt.subplots(1, len(L1APPS), figsize=(11, 2.6), sharey=False)
seq = {0: "#a9cdf4", 100: "#5c9fe8", 200: "#1a5aa3", 400: "#0f3866"}
for ax, a in zip(axs, L1APPS):
    for lat in LATS:
        pts = [(w, lat_row(a, w, lat)) for w in WARPS]; pts = [(w, r["cycles"]) for w, r in pts if r]
        lat_sat[(a, lat)] = saturation(pts)
        if pts and pts[0][0] == 1:
            ax.plot([p[0] for p in pts], [pts[0][1] / p[1] for p in pts], "-o", ms=3, lw=1.4, color=seq[lat], label=f"+{lat}")
        pp = [(w, lat_row(a, w, lat, True)) for w in WARPS]; pp = [(w, r["cycles"]) for w, r in pp if r]
        lat_sat[(a, lat, "pinned")] = saturation(pp)
        if lat == 400 and pp and pp[0][0] == 1:
            ax.plot([p[0] for p in pp], [pp[0][1] / p[1] for p in pp], ":", lw=1.4, color=seq[400], label="+400 pinned")
    ax.plot(WARPS, WARPS, "--", lw=0.8, color=MUTE); logax(ax, list(WARPS), [1, 2, 4, 8, 16, 32])
    ax.set_title(a, fontsize=9, loc="left"); ax.set_xlabel("warps")
axs[0].set_ylabel("speedup over 1 warp"); axs[0].legend(fontsize=6.5, frameon=False, title="added DRAM latency", title_fontsize=6.5)
fig.suptitle("Warp scaling under added memory latency (4 threads/warp; dotted: MSHR/LSU-pending pinned to latency-0 sizes)", fontsize=10, x=0.01, ha="left")
fig.tight_layout(rect=(0, 0, 1, 0.92)); fig.savefig(FIG / "wl_latency.svg"); fig.savefig(FIG / "wl_latency.svg".replace(".svg", ".png"), dpi=150); plt.close(fig)

# ---------------- issue width (I1) ----------------
iw_rows = []
for a in ORDER:
    for w in (8, 16, 32):
        b = db.e1(a, w, 4)
        for iw in ("2", "4"):
            r = db.g("I1", a, w, 4, 0, iw)
            if b and r: iw_rows.append((a, w, iw, b["cycles"] / r["cycles"], b["ipc"], r["ipc"]))
if iw_rows:
    fig, ax = plt.subplots(figsize=(10, 3.0))
    xs = range(len(ORDER)); width = 0.13
    for j, (w, iw) in enumerate([(8, "2"), (16, "2"), (32, "2"), (8, "4"), (16, "4"), (32, "4")]):
        vals = [next((r[3] for r in iw_rows if r[0] == a and r[1] == w and r[2] == iw), float("nan")) for a in ORDER]
        ax.bar([x + (j - 2.5) * width for x in xs], vals, width, label=f"{w} warps, iw {iw}",
               color=["#a9cdf4", "#5c9fe8", "#1a5aa3", "#f7c59f", "#f47230", "#a13d0d"][j])
    ax.axhline(1, color=MUTE, lw=0.8); ax.set_xticks(list(xs)); ax.set_xticklabels(ORDER, rotation=60, ha="right", fontsize=7)
    ax.set_ylabel("speedup over issue width 1"); ax.legend(fontsize=6.5, ncol=6, frameon=False, loc="upper left")
    ax.set_title("Issue width 2 and 4 vs 1 at the same warp count (4 threads/warp)", fontsize=10, loc="left")
    fig.tight_layout(); fig.savefig(FIG / "wl_issue_width.svg"); fig.savefig(FIG / "wl_issue_width.svg".replace(".svg", ".png"), dpi=150); plt.close(fig)

# ---------------- simple helpers for tables of variant runs ----------------
def variant_table(exps, configs, apps, base_fn):
    out = []
    for a in apps:
        for (w, t) in configs:
            b = base_fn(a, w, t)
            cells = []
            for e in exps:
                r = db.g(e, a, w, t)
                cells.append((r["cycles"] / b["cycles"]) if (r and b) else None)
            if any(c is not None for c in cells): out.append((a, w, t, b["cycles"] if b else None, cells))
    return out

SUB = ["vecadd", "sgemm", "sgemv", "relu", "madmax", "conv3", "mstress", "dotproduct", "raycast", "ocl_srad", "diverge_loop"]

# ---------------- cross-checks ----------------
checks = []
conf = dup_conflicts(db.dups)
checks.append(("Duplicate runs of the same config (two drivers or reruns) disagree", f"{len(conf)} of {len(db.dups)} duplicate pairs"))
# E4 (old) vs E1 rerun
import csv as _csv
e4 = [r for r in _csv.DictReader(open(EXP / "results_e4.csv"))]
same = diff = 0
for r in e4:
    n = db.e1(r["app"], int(r["warps"]), int(r["threads"]))
    if n: (same := same + 1) if str(n["cycles"]) == r["cycles"] else (diff := diff + 1)
checks.append(("Old E4 rows (2 Dec, Ubuntu 24.04) vs the same configs rerun here as E1", f"{same} identical, {diff} different"))
pc_same = pc_diff = 0; pc_list = []
for e in ("P4", "P7"):
    for r in db.ok:
        if r["exp"] != e: continue
        b = db.e1(r["app"], r["warps"], r["threads"])
        if b:
            if b["cycles"] == r["cycles"]: pc_same += 1
            else: pc_diff += 1; pc_list.append((e, r["app"], r["warps"], r["threads"], b["cycles"], r["cycles"]))
checks.append(("Cycles with --perf=4 (dcache) and --perf=7 (memory) vs --perf=1, same config", f"{pc_same} identical, {pc_diff} different"))
lp_same = lp_diff = 0
for r in db.ok:
    if r["exp"] == "L1p" and r["latency"] == 0:
        b = db.e1(r["app"], r["warps"], 4)
        if b: (lp_same := lp_same + 1) if b["cycles"] == r["cycles"] else (lp_diff := lp_diff + 1)
checks.append(("L1p at latency 0 (MSHR=16, LSU pending limit=32 pinned) vs E1 (the defaults at latency 0)", f"{lp_same} identical, {lp_diff} different"))
x3c1 = sum(1 for r in db.ok if r["exp"] == "X3c1")
fails = db.failed()
fail_by = collections.Counter((r["exp"], r["app"], r["status"]) for r in fails)

# ---------------- findings (holds / does not hold) ----------------
def f1(m):  # warps help almost linearly until 8-16 then stop
    s18, s1632 = m["s1_8_t4"], m["s16_32_t4"]
    if s18 is None or s1632 is None:
        s18, s1632 = m["s1_8_t16"], m["s16_32_t16"]
        if s18 is None or s1632 is None: return None
    return (s18 >= 0.7 * 8) and (s1632 < 1.15)
def f2(m):  # threads add work per instruction but do not reduce idle
    i2, i32, s = m["idle_t2_w4"], m["idle_t32_w4"], m["ts2_32_w4"]
    if None in (i2, i32, s): return None
    return abs(i32 - i2) <= 10
def f4(m):  # divergence costs a fixed share of lanes that warps do not recover
    lu = [db.e1(m["app"], w, 4) for w in WARPS]; lu = [r["simt_util"] / 4 for r in lu if r]
    if not lu or min(lu) >= 0.9: return None  # not divergent enough to test
    return (max(lu) - min(lu)) <= 0.10
F = {a: {"F1": f1(M[a]), "F2": f2(M[a]), "F4": f4(M[a])} for a in APPS}
f3 = {}
for a in L1APPS:
    s0, s4 = lat_sat.get((a, 0)), lat_sat.get((a, 400))
    f3[a] = None if (s0 is None or s4 is None) else (s4 > s0, s0, s4)

def count(key):
    v = [F[a][key] for a in APPS]
    return sum(1 for x in v if x is True), sum(1 for x in v if x is False), sum(1 for x in v if x is None)

# best shared config vs per-app best (questions 4.5.2, 8.3.5, 8.4)
CFGS = sorted({(w, 4) for w in WARPS} | {(w, 16) for w in WARPS} | {(4, t) for t in THREADS} | {(16, t) for t in THREADS})
full = [a for a in APPS if all(db.e1(a, w, t) for w, t in CFGS)]
def loss(a, cfg):
    best = min(db.e1(a, w, t)["cycles"] for w, t in CFGS)
    return db.e1(a, *cfg)["cycles"] / best
shared = None
if full:
    gm = {c: math.exp(statistics.mean(math.log(loss(a, c)) for a in full)) for c in CFGS}
    shared = min(gm, key=gm.get)
    shared_loss = {a: loss(a, shared) for a in full}
    best_cfg = {a: min(CFGS, key=lambda c: db.e1(a, *c)["cycles"]) for a in full}

# ---------------- HTML ----------------
def h(s): return html.escape(str(s))
def tbl(head, rows, cls=""):
    o = [f'<table class="{cls}"><thead><tr>' + "".join(f"<th>{h(x)}</th>" for x in head) + "</tr></thead><tbody>"]
    for r in rows: o.append("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>")
    return "\n".join(o) + "</tbody></table>"

npass = sum(1 for r in db.all if r["status"] == "PASS"); ntot = len(db.all)
nE1 = sum(1 for r in db.ok if r["exp"] == "E1")
cls_count = collections.Counter(M[a]["class"] for a in APPS)
per_app = []
for a in ORDER:
    m = M[a]
    per_app.append([f"<b>{h(a)}</b>", h(m["class"]),
        fmt(m["sat_t4"]), fmt(m["sat_t16"]), fmt(m["s1_8_t4"], x=True), fmt(m["s8_16_t4"], x=True),
        fmt(m["ipc_sat_t4"]), fmt(m["ipc32_t4"]),
        fmt(m["idle_t4"].get(1), 0), fmt(m["idle_t4"].get(16), 0), fmt(m["load_lat_16x4"], 1),
        fmt(m["div_share_16x4"], pct=True), fmt(m["lane_util_16x4"], pct=True), fmt(m["lane_t32_w4"], pct=True),
        fmt(m["occ_32x16"], 1), fmt(m["occ_4x32"], 1)])
cls_rows = [[f"<b>{h(a)}</b>", h(M[a]["class"]), h(", ".join(M[a]["limits"]))] for a in ORDER]
lim_count = collections.Counter(l for a in APPS for l in M[a]["limits"])

def yn(v): return "–" if v is None else ("holds" if v else "<b>does not hold</b>")
find_rows = [[f"<b>{h(a)}</b>", yn(F[a]["F1"]), yn(F[a]["F2"]), yn(F[a]["F4"])] for a in ORDER]
f3_rows = [[h(a), fmt(lat_sat.get((a, 0))), fmt(lat_sat.get((a, 100))), fmt(lat_sat.get((a, 200))), fmt(lat_sat.get((a, 400))),
            fmt(lat_sat.get((a, 400, "pinned"))), "–" if f3[a] is None else ("holds" if f3[a][0] else "<b>does not hold</b>")] for a in L1APPS]

c1 = count("F1"); c2 = count("F2"); c4 = count("F4")
f3h = sum(1 for v in f3.values() if v and v[0]); f3n = sum(1 for v in f3.values() if v and not v[0])

iw_tbl = [[h(a), str(w), iw, fmt(s, x=True), fmt(b1), fmt(b2)] for a, w, iw, s, b1, b2 in iw_rows]
x3 = variant_table(["X3c2", "X3c4"], [(4, 4), (8, 4), (16, 4)], SUB, lambda a, w, t: db.g("X3c1", a, w, t))
x4 = variant_table(["X4d8", "X4d64"], [(16, 4), (4, 4)], SUB, lambda a, w, t: db.e1(a, w, t))
x5 = variant_table(["X5ib1", "X5ib2", "X5ib8"], [(16, 4)], SUB, lambda a, w, t: db.e1(a, w, t))
l2 = variant_table(["X3c1"], [(4, 4), (8, 4), (16, 4)], SUB, lambda a, w, t: db.e1(a, w, t))
def vt(rows, heads):
    return tbl(["app", "W×T", "baseline cycles"] + heads, [[h(a), f"{w}×{t}", fmt(b)] + [("–" if c is None else f"{c:.3f}") for c in cells] for a, w, t, b, cells in rows])
x8 = []
for a in ("vecadd", "relu", "dotproduct", "conv3"):
    for (w, t) in ((32, 16), (4, 4)):
        rs, rl, rm = db.g("X8s", a, w, t), db.g("X8l", a, w, t), db.e1(a, w, t)
        x8.append([h(a), f"{w}×{t}"] + [("–" if not r else f'{r["cycles"]:,} / occ {r["occupancy"]:.1f}') for r in (rs, rm, rl)])
chase = [[h(e), str(w), ("–" if not db.g(e, a, w, 4) else f'{db.g(e, a, w, 4)["cycles"]:,} cyc, load_lat {db.g(e, a, w, 4)["load_lat"]:.1f}')]
         for e, a in (("X8w", "chase"), ("E1", "chase.cold")) for w in (1, 4)]
lat_chase = [[f"+{lat}", ("–" if not lat_row("chase.cold", 1, lat) else f'{lat_row("chase.cold", 1, lat)["load_lat"]:.1f}'),
              ("–" if not lat_row("chase.cold", 1, lat) else f'{lat_row("chase.cold", 1, lat)["cycles"]:,}')] for lat in LATS]
w64 = [(a, db.e1(a, 64, 4)) for a in ("vecadd", "sgemm")]
w64_fail = [r for r in db.all if r["exp"] == "E1" and r["warps"] == 64]

fail_rows = [[h(e), h(a), h(s), str(n)] for (e, a, s), n in sorted(fail_by.items())]
CSS = """
body{font-family:'DejaVu Sans',Arial,sans-serif;font-size:10pt;color:#191919;max-width:1100px;margin:auto;padding:0 18px}
h1{font-size:19pt;margin-bottom:2px} h2{font-size:13.5pt;border-bottom:1px solid #ddd;padding-bottom:3px;margin-top:26px} h3{font-size:11pt}
table{border-collapse:collapse;font-size:8.2pt;margin:8px 0} th,td{border:1px solid #d9d9d9;padding:2px 5px;text-align:right} th{background:#f3f5f7}
td:first-child,th:first-child{text-align:left} .note{color:#555;font-size:9pt} img{max-width:100%} .small td{font-size:7.6pt}
@page{size:A4 landscape;margin:12mm} h2,h3{break-after:avoid} img,table{break-inside:avoid}
"""
P = []
P.append(f"<h1>SimX workload sweep: warps, threads and latency across {len(APPS)} stock Vortex kernels</h1>")
P.append(f'<p class="note">Vortex 3fb83fda, SimX, 1 core, issue width pinned to 1 unless stated, RV32. {npass} passing runs of {ntot} recorded '
         f'({nE1} E1 rows used for the warp/thread sweep). Every number below is computed by <code>scripts/wl_report.py</code> from '
         f'<code>experiments/results.csv</code>; every row has a log in <code>experiments/logs/</code>. Apps, sizes and classes: <code>experiments/apps.tsv</code>; '
         f'decisions and failures: <code>NOTES.md</code>.</p>')

sat_hist = collections.Counter(M[a]["sat_t4"] for a in APPS)
deg_apps = [a for a in APPS if (M[a]["s8_16_t4"] or 2) < 0.97 or (M[a]["s16_32_t4"] or 2) < 0.97]
fq_rows = {a: (db.e1(a, 32, 4), db.g("X5fq8", a, 32, 4)) for a in ("madmax", "mixfu", "sgemmx", "async_barrier")}
fq_txt = ", ".join(f"{a} {b['cycles']/q['cycles']:.2f}x" for a, (b, q) in fq_rows.items() if b and q)
lane_div = [a for a in APPS if M[a]["lane_util_16x4"] is not None and M[a]["lane_util_16x4"] < 0.8]
iw16 = [r[3] for r in iw_rows if r[1] == 16 and r[2] == "2"]; iw8 = [r[3] for r in iw_rows if r[1] == 8 and r[2] == "2"]
P.append("<h2>Summary</h2><ul>")
P.append(f"<li><b>Warp scaling saturates, but where depends on the workload.</b> Smallest warp count reaching 90% of the best speedup at 4 threads per warp: " + ", ".join(f"{k} warps: {v} app{'s' if v != 1 else ''}" for k, v in sorted(sat_hist.items(), key=lambda kv: kv[0] or 0)) + ". The earlier 4-kernel finding (near-linear to 8, little after 16) holds for " + f"{count('F1')[0]} of {count('F1')[0]+count('F1')[1]} testable apps.</li>")
if deg_apps: P.append("<li><b>More warps can make a kernel slower:</b> " + ", ".join(f"{a} (8→16 warps {fmt(M[a]['s8_16_t4'], x=True)}, 16→32 {fmt(M[a]['s16_32_t4'], x=True)})" for a in deg_apps) + ".</li>")
if fq_txt: P.append(f"<li><b>For FP-heavy kernels the plateau is a functional-unit limit, not a warp limit.</b> The FPU allows 2 results in flight by default; with 8, cycles at 32 warps fall by {fq_txt}.</li>")
P.append(f"<li><b>Threads per warp</b> cut cycles nearly in proportion for most apps while idle stays put (F2 holds for {count('F2')[0]} of {count('F2')[0]+count('F2')[1]}); they stop helping when the app runs out of per-CTA lanes (fixed 16-thread CTAs) or memory bandwidth (sgemv, mstress).</li>")
P.append(f"<li><b>Divergence</b> keeps lane utilization below 80% at 16 warps for {', '.join(lane_div)}; the share stays flat as warps grow (F4 holds for {count('F4')[0]} of {count('F4')[0]+count('F4')[1]} testable).</li>")
P.append(f"<li><b>Added memory latency</b> moves the saturation point to more warps for {f3h} of {len([v for v in f3.values() if v])} latency apps (F3). Part of what lets warps keep up is that Vortex enlarges the MSHRs and LSU queue with the latency knob; pinning them back slows +400 runs by up to {max([1]+[db.g('L1p',a,w,4,400)['cycles']/db.g('E2',a,w,4,400)['cycles'] for a in L1APPS for w in WARPS if db.g('L1p',a,w,4,400) and db.g('E2',a,w,4,400)]):.2f}x.</li>")
if iw8 and iw16: P.append(f"<li><b>Issue width:</b> at 8 warps, where only the issue width changes (both settings use the round-robin arbiter), going from 1 to 2 issue slots gives a median {statistics.median(iw8):.2f}x; at 16 warps the median is {statistics.median(iw16):.2f}x, but there the arbiter also changes (GreedyMatrix with 16 warps in one slice, GreedyRR with 8 per slice), so the two effects are not separated.</li>")
P.append("</ul>")

P.append("<h2>1. What was run</h2>")
P.append(f"<p>{len(APPS)} apps in {len(cls_count)} classes ({', '.join(f'{k} {v}' for k, v in sorted(cls_count.items()))}); "
         f"{sum(1 for a in APPS if M[a]['opencl'])} are OpenCL (Rodinia-style, through PoCL). Each app has a fixed total amount of work across all "
         "configurations. Core sweep (exp E1): warps 1–32 at 4 and 16 threads, threads 2–32 at 4 and 16 warps (18 unique configs). "
         "Classes were set by reading each kernel's source and disassembly, not by name (see NOTES.md for corrections).</p>")
P.append("<h2>2. Warp scaling, per app</h2><img src='figures_wl/wl_warps.png'>")
P.append("<p class='note'>Apps whose stock host code fixes a 16-thread CTA (sgemmx, async_barrier, ocl_hotspot, ocl_nw, ocl_bfs) cannot run at 1×4 or 2×4; they have no 4-thread curve from 1 warp. Their 16-thread curve is complete.</p>")
P.append("<img src='figures_wl/wl_idle.png'>")
P.append("<h2>3. Thread scaling, per app</h2><img src='figures_wl/wl_threads.png'>")
P.append("<h2>4. Per-app table</h2>")
P.append(tbl(["app", "class", "sat. warps t=4", "sat. warps t=16", "1→8 warps (t=4)", "8→16 warps (t=4)", "IPC at sat. (t=4)", "IPC 32w×4t",
              "idle% 1w", "idle% 16w", "load lat 16×4", "divergent-branch share 16×4", "lane util 16×4", "lane util 4×32", "occupancy 32×16", "occupancy 4×32"], per_app, "small"))
P.append("<p class='note'>Saturation point: smallest warp count whose cycles are within 90% of the best speedup (best cycles / cycles ≥ 0.9). "
         "IPC counts warp instructions per cycle; with issue width 1 the ceiling is 1.0. Lane utilization = simt_util / threads per warp. "
         "Divergent-branch share = SPLITs that split / all branch instructions.</p>")
P.append("<h2>5. What limits each app at the plateau (counter evidence only)</h2>")
P.append("<p>Rules (the first five are from the handoff; the sixth was added after the FPU finding). An app can get several labels:</p><ul>" + "".join(f"<li><b>{h(k)}</b>: {h(v)}</li>" for k, v in RULES) + "</ul>")
P.append(tbl(["app", "class", "limiter labels"], cls_rows))
P.append("<p>Label counts: " + ", ".join(f"{h(k)} {v}" for k, v in lim_count.most_common()) + ".</p>")
P.append("<h2>6. Does the earlier 4-kernel story hold?</h2>")
P.append(f"""<ul>
<li><b>F1. Warps help almost linearly until 8–16, then stop.</b> Test: 1→8 warps gives at least 0.7×8 = 5.6x and 16→32 warps gives less than 1.15x (4 threads; 16 threads where 4 cannot start at 1 warp). Holds for {c1[0]}, does not hold for {c1[1]}, not testable for {c1[2]}.</li>
<li><b>F2. Threads per warp add work per instruction but do not reduce idle time.</b> Test: at 4 warps, idle at 32 threads within 10 points of idle at 2 threads. Holds for {c2[0]}, does not hold for {c2[1]}, not testable for {c2[2]}.</li>
<li><b>F3. Longer latency moves the saturation point to more warps.</b> Test: saturation warp count at +400 cycles larger than at +0 (4 threads, warps 1–32). Holds for {f3h} of {len([v for v in f3.values() if v])} latency apps; does not hold for {f3n}.</li>
<li><b>F4. Divergence costs a fixed share of lanes that warps do not recover.</b> Test, for apps whose lane utilization at 4 threads drops below 90% somewhere: lane utilization varies by at most 10 points across 1–32 warps. Holds for {c4[0]}, does not hold for {c4[1]}; {c4[2]} apps are not divergent enough to test.</li></ul>""")
P.append(tbl(["app", "F1", "F2", "F4"], find_rows))
P.append("<h3>F3: saturation warp count by added latency</h3>" + tbl(["app", "+0", "+100", "+200", "+400", "+400 pinned", "F3"], f3_rows))
P.append("<img src='figures_wl/wl_latency.png'>")
P.append("<p class='note'>Pinned: DCACHE_MSHR_SIZE=16 and LSU_PENDING_LIMIT=32, their values at latency 0. Without pinning, Vortex enlarges both when the latency knob is raised (VX_config.toml:146, :294).</p>")
P.append("<h3>chase.cold (one thread, cold misses): a direct read of memory latency</h3>" + tbl(["added latency", "load latency (cycles)", "cycles at 1 warp"], lat_chase))
P.append("<h2>7. Confounds and memory system (Phase 3)</h2>")
if iw_rows:
    P.append("<h3>Issue width (I1)</h3><img src='figures_wl/wl_issue_width.png'>")
    P.append("<p class='note'>At issue width 2, 16 warps are 8 per issue slice, so the slice arbiter is GreedyRR (≤ 8 warps per slice) instead of GreedyMatrix: comparing 16 warps at iw 1 and iw 2 changes both the issue width and the arbiter; 8 warps at iw 1 vs 2 changes only the issue width (both GreedyRR).</p>")
    P.append(tbl(["app", "warps", "issue width", "speedup vs iw 1", "IPC iw 1", "IPC iw n"], iw_tbl, "small"))
fq = variant_table(["X5fq8"], [(4, 4), (16, 4), (32, 4)], ["madmax", "mixfu", "sgemmx", "async_barrier", "sgemm", "sort"], lambda a, w, t: db.e1(a, w, t))
if fq:
    P.append("<h3>FPU in-flight limit (X5fq8)</h3><p>The SimX FPU accepts a new operation only while the number of results in flight is below its output capacity, VX_CFG_FPU_QUEUE_SIZE = 2 x (SIMD width / FPU lanes) = 2 by default (sim/simx/fpu_unit.cpp:521-522; VX_config.toml:158). With FMA latency 8 (VX_config.toml:167) that allows about 2 FP operations per 8 cycles per FPU block, whatever the warp count. Rerun with FPU_QUEUE_SIZE=8 (cycles relative to the default; below 1 = faster):</p>" + vt(fq, ["FPU_QUEUE_SIZE=8"]))
if l2: P.append("<h3>L2 on vs off (1 core)</h3>" + vt(l2, ["L2 on / off (cycles ratio)"]))
if x3: P.append("<h3>Cores (L2 on): cycles relative to 1 core, same warps per core, same total work</h3>" + vt(x3, ["2 cores", "4 cores"]))
if x4: P.append("<h3>Data cache size: cycles relative to the 16 KB default</h3>" + vt(x4, ["8 KB", "64 KB"]))
if x5: P.append("<h3>Instruction buffer depth: cycles relative to the default (4)</h3>" + vt(x5, ["1", "2", "8"]))
P.append("<h3>Problem size (X8): cycles / occupancy at small, main and large sizes</h3>" + tbl(["app", "W×T", "small", "main (apps.tsv)", "large"], x8))
P.append("<h3>Warm vs cold pointer chase</h3>" + tbl(["exp", "warps", "result"], chase))
if w64_fail or any(r for _, r in w64):
    P.append("<p>64 warps: " + "; ".join(f"{h(r['app'])} {h(r['status'])}" + (f" ({r['cycles']:,} cycles)" if r["cycles"] else "") for r in w64_fail) + ".</p>")
P.append("<h2>8. Checks</h2>" + tbl(["check", "result"], [[h(a), h(b)] for a, b in checks]))
if pc_list: P.append("<p>Perf-class cycle differences: " + h(pc_list[:10]) + "</p>")
P.append("<h3>Runs that did not pass (recorded, excluded)</h3>" + tbl(["exp", "app", "status", "count"], fail_rows, "small"))
if shared:
    P.append("<h2>9. One configuration for all apps vs each app's best</h2>")
    P.append(f"<p>Over the {len(CFGS)} warp/thread configurations, for the {len(full)} apps that ran at all of them, the single configuration with the lowest geometric-mean slowdown against each app's own best is {shared[0]} warps × {shared[1]} threads. "
             f"Slowdown at that shared configuration: median {statistics.median(shared_loss.values()):.2f}x, worst {max(shared_loss.values()):.2f}x ({h(max(shared_loss, key=shared_loss.get))}).</p>")
    P.append(tbl(["app", "best config (W×T)", "slowdown at shared config"], [[h(a), f"{best_cfg[a][0]}×{best_cfg[a][1]}", f"{shared_loss[a]:.2f}x"] for a in sorted(full, key=lambda a: -shared_loss[a])], "small"))
P.append("""<h2>10. Caveats</h2><ul>
<li>SimX is cycle-approximate, not the RTL. One core, L2 off unless stated, issue width pinned to 1 unless stated.</li>
<li>At issue width 1 the issue arbiter changes from GreedyRR to GreedyMatrix above 8 warps (sim/simx/core.cpp:113), inside the warp sweep.</li>
<li>Problem sizes were chosen to fill 512 hardware threads and keep 1-warp runs short; the X8 table shows how much results move with size.</li>
<li>Several stock apps fix their CTA / work-group size (16 threads), so they cannot run where W×T &lt; 16 and fill at most half a 32-thread warp.</li>
<li>raycast prints PASSED without a reference check (its output image is not compared).</li>
<li>Counters are end-of-run totals; behaviour over time (phases) is not measured (NOTES.md, X7).</li></ul>""")

P.append("""<h2>11. Mechanisms behind the measured results</h2>
<p>Each row links a measured pattern to the SimX mechanism that produces it (details and more citations: <code>report/microarchitecture.md</code>, verified against the source in three adversarial rounds).</p>
<table><thead><tr><th>Measured pattern</th><th>Mechanism in SimX 3fb83fda</th></tr></thead><tbody>
<tr><td>IPC never exceeds 1 at issue width 1; apps near IPC 0.8–0.85 stop gaining from warps; issue width 2 helps most once ≥ 8 warps are resident</td><td>One issue arbiter per issue slice grants one instruction per cycle (sim/simx/core.cpp:113, 833-1023); ISSUE_WIDTH slices, warp w in slice w % ISSUE_WIDTH (core.cpp:840-841).</td></tr>
<tr><td>Idle falls as warps are added, until other limits bind</td><td>Idle counts cycles in which no fetch slice had a ready warp; a warp is not ready while its next instruction waits on the per-warp, per-register scoreboard (RAW/WAW) or while it is suspended after fetching a branch (scheduler.cpp:207-216; core.cpp:779-798).</td></tr>
<tr><td>Wider warps cut cycles in proportion but leave idle unchanged</td><td>NUM_THREADS sets SIMD_WIDTH and the ALU/FPU/LSU lane count (VX_config.toml:72, 124, 128), so a wider warp does more work per issued instruction; the number of schedulable entities (warps) does not change.</td></tr>
<tr><td>FP-heavy kernels plateau at low IPC with all warps resident; FPU_QUEUE_SIZE=8 removes most of it</td><td>The FPU admits an operation only while results in flight are below its output capacity, FPU_QUEUE_SIZE = 2 × (SIMD width / FPU lanes) = 2 (sim/simx/fpu_unit.cpp:521-522; VX_config.toml:158), against an 8-cycle FMA (VX_config.toml:167).</td></tr>
<tr><td>Divergent kernels lose a fixed share of lanes that more warps do not recover</td><td>SPLIT pushes an IPDOM entry and runs one side of the branch with a reduced thread mask; JOIN restores it (sim/simx/wctl_unit.cpp:116-125). Lanes belong to one warp, and the warp is the smallest unit the scheduler picks.</td></tr>
<tr><td>The stock diverge kernel shows 0 divergence</td><td>The compiler if-converts its branches into Zicond czero operations (M-007), so no SPLIT executes.</td></tr>
<tr><td>Above 8 warps per slice the scaling curve can change shape</td><td>The issue arbiter is GreedyRR up to 8 warps per slice and GreedyMatrix above (sim/simx/core.cpp:113).</td></tr>
<tr><td>Added DRAM latency needs more warps; pinning MSHR / LSU pending slows long-latency runs</td><td>PLATFORM_MEMORY_LATENCY adds fixed cycles to each DRAM response; LSU_PENDING_LIMIT and DCACHE_MSHR_SIZE are derived from the bytes needed in flight, so they grow with that latency (VX_config.toml:146, 294).</td></tr>
<tr><td>Five stock apps fail at W×T &lt; 16</td><td>The runtime rejects a CTA larger than warps × threads per core (sw/runtime/common/queue.cpp:360; legacy_utils.cpp:134-135).</td></tr>
</tbody></table>""")

doc = f"<!doctype html><html><head><meta charset='utf-8'><title>SimX workload sweep</title><style>{CSS}</style></head><body>{''.join(P)}</body></html>"
(OUT / "simx_workloads.html").write_text(doc)
try:
    from weasyprint import HTML
    HTML(filename=str(OUT / "simx_workloads.html"), base_url=str(OUT)).write_pdf(str(OUT / "simx_workloads.pdf"))
    print("pdf written")
except Exception as e:
    print("PDF not written:", e)

# ---------------- machine-readable summary for the evidence builder ----------------
summary = {"metrics": M, "lat_sat": {f"{k[0]}|{k[1]}" + ("|pinned" if len(k) > 2 else ""): v for k, v in lat_sat.items()},
           "findings": F, "f3": f3, "checks": checks, "iw_rows": iw_rows, "x3": x3, "x4": x4, "x5": x5, "l2": l2,
           "shared": shared, "shared_loss": shared_loss if shared else None, "best_cfg": best_cfg if shared else None,
           "fail_by": {"|".join(k): v for k, v in fail_by.items()}, "npass": npass, "ntot": ntot}
(OUT / "simx_workloads_summary.json").write_text(json.dumps(summary, indent=1, default=str))
print("report written:", OUT / "simx_workloads.html")
