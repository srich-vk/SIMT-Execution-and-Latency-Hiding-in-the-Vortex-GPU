#!/usr/bin/env python3
"""Behaviour over time (exp X7) from SimX level-3 issue traces (experiments/traces/*.trace.gz, made by
experiments/run_trace.sh at 8 warps x 4 threads, issue width 1, latency 0).
For each trace: per-window IPC, warps issuing, active lanes per instruction, unit mix, idle gaps; how abruptly
the IPC level changes; and how long the issue arbiter keeps choosing the same warp.
Checks every trace: issue lines = instrs reported by PERF; cycles equal the E1 row when the size matches the sweep.
Outputs: experiments/traces/timeline_summary.csv, experiments/traces/<app>_windows.csv,
         report/figures_wl/wl_timeline.png (+ .svg). Usage: python scripts/wl_timeline.py"""
import gzip, re, csv, math, statistics, pathlib, collections, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from wl_data import DB, EXP, ROOT
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

TR = EXP / "traces"; FIG = ROOT / "report/figures_wl"
db = DB()
plan = [l.rstrip("\n").split("\t") for l in open(TR / "plan.txt") if l.strip()]
LINE = re.compile(r"^TRACE\s+(\d+): \S+-pipeline issue: cid=\d+, wid=(\d+), cta_id=\d+, tmask=([01]+), PC=0x([0-9a-f]+).*?ex=([A-Z]+)")
NWIN = 200
summ = []
series = {}
for app, args in plan:
    f = TR / f"{app}_w8_t4.trace.gz"
    if not f.exists(): continue
    ev = []; perf_cycles = perf_instrs = None; passed = False
    with gzip.open(f, "rt", errors="replace") as fh:
        for line in fh:
            m = LINE.match(line)
            if m:
                ev.append((int(m[1]), int(m[2]), m[3].count("1"), m[5])); continue
            if line.startswith("PERF: instrs="):
                mm = re.search(r"instrs=(\d+), cycles=(\d+)", line); perf_instrs, perf_cycles = int(mm[1]), int(mm[2])
            if line.startswith(("PASSED", "Passed!")): passed = True
    if not ev: continue
    t0, t1 = ev[0][0], ev[-1][0]
    span = t1 - t0 + 1
    wsz = max(500, math.ceil(span / NWIN))
    nw = math.ceil(span / wsz)
    cnt = [0] * nw; lanes = [0] * nw; warps = [set() for _ in range(nw)]; units = [collections.Counter() for _ in range(nw)]
    for c, w, l, u in ev:
        i = (c - t0) // wsz
        cnt[i] += 1; lanes[i] += l; warps[i].add(w); units[i][u] += 1
    ipc = [x / wsz for x in cnt]
    nwarps = [len(s) for s in warps]
    mlanes = [(lanes[i] / cnt[i]) if cnt[i] else 0 for i in range(nw)]
    med = statistics.median(ipc)
    # abrupt changes: IPC jump between adjacent windows larger than 0.25 (a quarter of the issue limit)
    jumps = [abs(ipc[i] - ipc[i - 1]) for i in range(1, nw)]
    abrupt = sum(1 for j in jumps if j > 0.25)
    # stretches of consecutive windows with IPC below half the median (low-activity phases)
    low_runs, run = [], 0
    for x in ipc:
        if x < 0.5 * med: run += 1
        else:
            if run: low_runs.append(run); run = 0
    if run: low_runs.append(run)
    # idle gaps: cycles between consecutive issues longer than 200 cycles (e.g. kernel launch boundaries)
    gaps = [ev[i][0] - ev[i - 1][0] for i in range(1, len(ev)) if ev[i][0] - ev[i - 1][0] > 200]
    # fine-grain view (100-cycle windows): share of the run with fewer than half / fewer than all warps issuing,
    # and the end tail = cycles after the last 100-cycle window in which all 8 warps issued
    fw = 100; nf = math.ceil(span / fw); fws = [set() for _ in range(nf)]; fcnt = [0] * nf
    for c, w, l, u in ev:
        j = (c - t0) // fw; fws[j].add(w); fcnt[j] += 1
    full = [j for j in range(nf) if len(fws[j]) >= 8]
    tail = (nf - 1 - full[-1]) * fw if full else span
    head = (full[0]) * fw if full else span
    gap_hist = collections.Counter()
    for i in range(1, len(ev)):
        g = ev[i][0] - ev[i - 1][0]
        if g > 20: gap_hist[">20"] += 1
        if g > 50: gap_hist[">50"] += 1
        if g > 100: gap_hist[">100"] += 1
    # arbiter persistence: run lengths of consecutive issues by the same warp
    runs, cur = [], 1
    for i in range(1, len(ev)):
        if ev[i][1] == ev[i - 1][1]: cur += 1
        else: runs.append(cur); cur = 1
    runs.append(cur)
    runs.sort()
    e1 = db.e1(app, 8, 4)
    same_size = e1 is not None and (db.apps[app]["args"] == args or (app == "mstress" and args == "-n 2048"))
    row = {"app": app, "args": args, "passed": passed, "instrs_perf": perf_instrs, "issue_events": len(ev),
           "cycles_perf": perf_cycles, "e1_cycles": e1["cycles"] if (e1 and same_size) else "",
           "cycles_match_e1": (perf_cycles == e1["cycles"]) if (e1 and same_size) else "n/a (reduced size)",
           "window_cycles": wsz, "windows": nw, "ipc_mean": sum(cnt) / (nw * wsz), "ipc_median": med,
           "ipc_cv": statistics.pstdev(ipc) / (sum(ipc) / nw) if sum(ipc) else 0,
           "ipc_p10": sorted(ipc)[nw // 10], "ipc_p90": sorted(ipc)[(9 * nw) // 10],
           "abrupt_changes": abrupt, "max_jump": max(jumps) if jumps else 0,
           "low_phases": len(low_runs), "low_phase_windows_total": sum(low_runs), "low_phase_longest_windows": max(low_runs) if low_runs else 0,
           "warps_issuing_min": min(nwarps), "warps_issuing_median": statistics.median(nwarps), "windows_below_half_warps": sum(1 for n in nwarps if n < 4),
           "lanes_min": min(x for x in mlanes if x) if any(mlanes) else 0, "lanes_median": statistics.median([x for x in mlanes if x]) if any(mlanes) else 0,
           "gaps_over_200": len(gaps), "gap_cycles_share": sum(gaps) / span,
           "gaps_over_20": gap_hist[">20"], "gaps_over_50": gap_hist[">50"], "gaps_over_100": gap_hist[">100"],
           "ramp_up_cycles": head, "tail_cycles": tail, "tail_share": tail / span,
           "fine_windows_lt4_warps_share": sum(1 for j in range(nf) if len(fws[j]) < 4) / nf,
           "lanes_p10": sorted(mlanes)[nw // 10], "lanes_p90": sorted(mlanes)[(9 * nw) // 10],
           "same_warp_run_mean": sum(runs) / len(runs), "same_warp_run_p50": runs[len(runs) // 2], "same_warp_run_p90": runs[(9 * len(runs)) // 10],
           "same_warp_run_max": runs[-1]}
    summ.append(row)
    series[app] = (ipc, nwarps, mlanes, wsz)
    with open(TR / f"{app}_windows.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["window_start_cycle", "issued", "ipc", "warps_issuing", "mean_active_lanes", "alu", "lsu", "fpu", "sfu"])
        for i in range(nw):
            w.writerow([t0 + i * wsz, cnt[i], f"{ipc[i]:.4f}", nwarps[i], f"{mlanes[i]:.3f}", units[i]["ALU"], units[i]["LSU"], units[i]["FPU"], units[i]["SFU"]])
with open(TR / "timeline_summary.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(summ[0].keys())); w.writeheader(); w.writerows(summ)

# figure: IPC (line) and warps issuing (shaded) over normalised time, one panel per app
n = len(series); cols = 4; rows = math.ceil(n / cols)
fig, axs = plt.subplots(rows, cols, figsize=(11, rows * 1.9), sharex=True)
for ax, (app, (ipc, nwarps, mlanes, wsz)) in zip(axs.flat, series.items()):
    x = [i / len(ipc) for i in range(len(ipc))]
    ax2 = ax.twinx(); ax2.fill_between(x, nwarps, step="post", color="#a9cdf4", alpha=0.6, lw=0); ax2.set_ylim(0, 8.5); ax2.set_yticks([0, 4, 8])
    ax2.tick_params(labelsize=6, colors="#5c9fe8")
    ax.plot(x, ipc, color="#191919", lw=0.9); ax.set_ylim(0, 1.0); ax.set_zorder(ax2.get_zorder() + 1); ax.patch.set_visible(False)
    ax.set_title(f"{app} ({wsz:,} cyc/window)", fontsize=7.5, loc="left"); ax.tick_params(labelsize=6)
for ax in axs.flat[n:]: ax.axis("off")
fig.suptitle("Behaviour over time at 8 warps x 4 threads: IPC per window (black, left axis) and warps that issued in the window (blue, right axis)", fontsize=9, x=0.01, ha="left")
fig.supxlabel("fraction of run", fontsize=8)
fig.tight_layout(rect=(0, 0, 1, 0.96)); fig.savefig(FIG / "wl_timeline.svg"); fig.savefig(FIG / "wl_timeline.png", dpi=150); plt.close(fig)
for r in summ:
    print(f"   ramp {r['ramp_up_cycles']} tail {r['tail_cycles']} ({100*r['tail_share']:.1f}%) <4warps(100c) {100*r['fine_windows_lt4_warps_share']:.1f}% gaps>20/50/100 {r['gaps_over_20']}/{r['gaps_over_50']}/{r['gaps_over_100']} lanes p10-p90 {r['lanes_p10']:.2f}-{r['lanes_p90']:.2f}") if False else None
    print(f"{r['app']:14s} ev={r['issue_events']} perf={r['instrs_perf']} match={r['cycles_match_e1']} ipc mean {r['ipc_mean']:.2f} p10 {r['ipc_p10']:.2f} p90 {r['ipc_p90']:.2f} cv {r['ipc_cv']:.2f} abrupt {r['abrupt_changes']} low_phases {r['low_phases']} gaps {r['gaps_over_200']} ({100*r['gap_cycles_share']:.1f}%) warps med {r['warps_issuing_median']} lanes {r['lanes_min']:.2f}-{r['lanes_median']:.2f} same-warp run p50 {r['same_warp_run_p50']} p90 {r['same_warp_run_p90']}")
    print(f"   ramp {r['ramp_up_cycles']} tail {r['tail_cycles']} ({100*r['tail_share']:.1f}%) <4warps(100c) {100*r['fine_windows_lt4_warps_share']:.1f}% gaps>20/50/100 {r['gaps_over_20']}/{r['gaps_over_50']}/{r['gaps_over_100']} lanes p10-p90 {r['lanes_p10']:.2f}-{r['lanes_p90']:.2f} cycles {r['cycles_perf']}")
