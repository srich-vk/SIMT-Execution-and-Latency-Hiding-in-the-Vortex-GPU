#!/usr/bin/env python3
"""Shared data layer for the workload-sweep report (Phase 4).
Every number used by the figures, the report and the measurement evidence is computed here from
experiments/results.csv (+ results_e4.csv for the E4 cross-check) and experiments/apps.tsv.
Nothing is typed in by hand."""
import csv, json, pathlib, collections, math

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXP = ROOT / "experiments"
KEY = ("exp", "app", "warps", "threads", "latency", "issue_width")
INTS = ("warps", "threads", "latency", "cycles", "instrs", "branches", "divergent")
FLOATS = ("ipc", "idle_pct", "occupancy", "simt_util", "stall_scrb_pct", "stall_ibuf_pct",
          "stall_opds_pct", "stall_lsu_pct", "load_lat")
CLASS_ORDER = ["streaming", "dense", "memlat", "irregular", "stencil", "reduction", "divergent", "sync"]


def _num(r):
    for k in INTS:
        try: r[k] = int(r[k])
        except (ValueError, TypeError): r[k] = None
    for k in FLOATS:
        try: r[k] = float(r[k])
        except (ValueError, TypeError): r[k] = None
    return r


def load_rows(path=EXP / "results.csv"):
    """All rows, deduplicated on the key (a config run twice gives identical numbers; the first is kept,
    and any disagreement between duplicates is reported by dup_conflicts())."""
    seen, rows, dups = {}, [], []
    for r in csv.DictReader(open(path)):
        k = tuple(r[c] for c in KEY)
        if k in seen:
            dups.append((seen[k], r)); continue
        seen[k] = r; rows.append(r)
    return [_num(r) for r in rows], dups


def dup_conflicts(dups):
    out = []
    for a, b in dups:
        if a["status"] == b["status"] == "PASS" and str(a["cycles"]) != str(b["cycles"]):
            out.append((a, b))
    return out


def load_apps():
    apps = {}
    for line in open(EXP / "apps.tsv"):
        if line.startswith("app\t") or not line.strip(): continue
        a, args, cls, notes = (line.rstrip("\n").split("\t") + ["", "", "", ""])[:4]
        apps[a] = {"args": args, "class": cls, "notes": notes,
                   "opencl": a.startswith("ocl_"), "phase3_only": "Phase 3 only" in notes}
    return apps


class DB:
    def __init__(self):
        self.all, self.dups = load_rows()
        self.apps = load_apps()
        self.ok = [r for r in self.all if r["status"] == "PASS" and r["cycles"]]
        self.idx = {(r["exp"], r["app"], r["warps"], r["threads"], r["latency"], r["issue_width"]): r for r in self.ok}

    def g(self, exp, app, w, t, lat=0, iw="1"):
        return self.idx.get((exp, app, w, t, lat, str(iw)))

    def e1(self, app, w, t):
        return self.g("E1", app, w, t)

    def failed(self, exp=None):
        return [r for r in self.all if r["status"] != "PASS" and (exp is None or r["exp"] == exp)]

    def sweep_apps(self):
        return [a for a, v in self.apps.items() if not v["phase3_only"]]


WARPS = (1, 2, 4, 8, 16, 32)
THREADS = (2, 4, 8, 16, 32)


def curve_w(db, app, t, exp="E1", lat=0, iw="1"):
    return [(w, db.g(exp if not (exp == "E2" and lat == 0) else "E1", app, w, t, lat, iw)) for w in WARPS]


def saturation(points):
    """points: [(x, cycles)] (only present ones). Smallest x whose cycles are within 90% of the best
    speedup, i.e. best_cycles / cycles >= 0.9. Independent of which x is the baseline."""
    pts = [(x, c) for x, c in points if c]
    if not pts: return None
    best = min(c for _, c in pts)
    for x, c in sorted(pts):
        if best / c >= 0.9: return x
    return None


import re as _re
def perf_detail(app, w, t):
    """dcache (class 4) and memory (class 7) counters, parsed directly from the P4/P7 logs."""
    out = {}
    try:
        s = open(EXP / f"logs/P4_{app}_w{w}_t{t}_l0_iw1.log", errors="replace").read()
        m = _re.search(r"dcache: reqs=(\d+), miss_r=(\d+) \(hit=(\d+)%\), miss_w=(\d+) \(hit=(\d+)%\), evicts=(\d+), bank_st=(\d+) \(utility=(\d+)%\)", s)
        if m: out.update(dc_reqs=int(m[1]), dc_hit_r=int(m[3]), dc_bank_st=int(m[7]))
    except FileNotFoundError: pass
    try:
        s = open(EXP / f"logs/P7_{app}_w{w}_t{t}_l0_iw1.log", errors="replace").read()
        m = _re.search(r"PERF: memory: reqs=(\d+) \(r=(\d+), w=(\d+)\), lat=([\d.]+) cyc", s)
        if m: out.update(mem_reqs=int(m[1]), mem_lat=float(m[4]))
    except FileNotFoundError: pass
    return out


def app_metrics(db, app):
    m = {"app": app, "class": db.apps[app]["class"], "opencl": db.apps[app]["opencl"], "notes": db.apps[app]["notes"]}
    for t in (4, 16):
        cw = {w: db.e1(app, w, t) for w in WARPS}
        pts = [(w, r["cycles"]) for w, r in cw.items() if r]
        m[f"w_pts_t{t}"] = len(pts)
        m[f"sat_t{t}"] = saturation(pts)
        c1 = cw[1]["cycles"] if cw[1] else None
        m[f"s1_8_t{t}"] = (c1 / cw[8]["cycles"]) if c1 and cw[8] else None
        m[f"s8_16_t{t}"] = (cw[8]["cycles"] / cw[16]["cycles"]) if cw[8] and cw[16] else None
        m[f"s16_32_t{t}"] = (cw[16]["cycles"] / cw[32]["cycles"]) if cw[16] and cw[32] else None
        m[f"best_speedup_t{t}"] = (c1 / min(c for _, c in pts)) if c1 and pts else None
        m[f"ipc32_t{t}"] = cw[32]["ipc"] if cw[32] else None
        sat = m[f"sat_t{t}"]
        m[f"ipc_sat_t{t}"] = cw[sat]["ipc"] if sat and cw[sat] else None
        m[f"idle_t{t}"] = {w: (cw[w]["idle_pct"] if cw[w] else None) for w in WARPS}
    r164, r432, r3216 = db.e1(app, 16, 4), db.e1(app, 4, 32), db.e1(app, 32, 16)
    m["load_lat_16x4"] = r164["load_lat"] if r164 else None
    m["div_share_16x4"] = (r164["divergent"] / r164["branches"]) if r164 and r164["branches"] else None
    m["divergent_16x4"] = r164["divergent"] if r164 else None
    m["lane_util_16x4"] = (r164["simt_util"] / 4) if r164 and r164["simt_util"] is not None else None
    lanes = {}
    for t in THREADS:
        r = db.e1(app, 4, t)
        lanes[t] = (r["simt_util"] / t) if r and r["simt_util"] is not None else None
    m["lane_util_w4"] = lanes
    m["occ_32x16"] = r3216["occupancy"] if r3216 else None
    pd = perf_detail(app, 32, 16)
    m["dc_hit_r_32x16"] = pd.get("dc_hit_r")
    m["dram_per_kcyc_32x16"] = (1000 * pd["mem_reqs"] / r3216["cycles"]) if r3216 and "mem_reqs" in pd else None
    m["dram_lat_32x16"] = pd.get("mem_lat")
    pd16 = perf_detail(app, 16, 4)
    m["dc_hit_r_16x4"] = pd16.get("dc_hit_r")
    r32, rq = db.e1(app, 32, 4), db.g("X5fq8", app, 32, 4)
    m["fpuq8_speedup_32x4"] = (r32["cycles"] / rq["cycles"]) if r32 and rq else None
    r164b, rd = db.e1(app, 16, 4), db.g("D2dq8", app, 16, 4)
    m["dq8_speedup_16x4"] = (r164b["cycles"] / rd["cycles"]) if r164b and rd else None
    m["occ_4x32"] = r432["occupancy"] if r432 else None
    # thread sweep: speedup over 2 threads at 4 and 16 warps; idle change
    for w in (4, 16):
        ct = {t: db.e1(app, w, t) for t in THREADS}
        m[f"t_pts_w{w}"] = sum(1 for v in ct.values() if v)
        m[f"ts2_32_w{w}"] = (ct[2]["cycles"] / ct[32]["cycles"]) if ct[2] and ct[32] else None
        m[f"idle_t2_w{w}"] = ct[2]["idle_pct"] if ct[2] else None
        m[f"idle_t32_w{w}"] = ct[32]["idle_pct"] if ct[32] else None
        m[f"load_lat_t2_w{w}"] = ct[2]["load_lat"] if ct[2] else None
        m[f"load_lat_t32_w{w}"] = ct[32]["load_lat"] if ct[32] else None
        m[f"lane_t32_w{w}"] = (ct[32]["simt_util"] / 32) if ct[32] and ct[32]["simt_util"] is not None else None
    return m


# ---- limiter classification (counter evidence only; the rule is printed in the report) ----
RULES = [
    ("work-limited", "occupancy at 32 warps x 16 threads below 80% of 32 (the app cannot keep the warps busy; the other apps sit at 88-100%)"),
    ("divergence-limited", "lane utilization (simt_util / T) at 16 warps x 4 threads below 75%"),
    ("issue-limited", "IPC at 32 warps x 4 threads at least 0.80 (issue width is 1, so 1.0 is the ceiling)"),
    ("latency-limited", "idle still falling at the end of the warp sweep: idle(32w) at least 5 points below idle(16w) at 4 threads, and 16->32 warps gives at least 1.10x"),
    ("memory-limited", "at 16 warps, load latency at least doubles from 2 to 32 threads while idle at 32 threads is not more than 5 points below idle at 2 threads"),
    ("memory-limited (corroborated)", "the memory-limited rule above AND, at 32 warps x 16 threads, dcache read hit rate below 60% (--perf=4) and at least 50 DRAM requests per 1000 cycles (--perf=7). Added after reading the P4/P7 counters (not in the handoff); apps meeting only the load-latency rule are labelled 'load latency rises with T (not memory-bound by cache/DRAM counters)'"),
    ("dispatch-queue-limited", "added after diagnosing the diverge plateau (not in the handoff): rerunning at 16 warps x 4 threads with VX_CFG_DISPATCH_QUEUE_SIZE=8 instead of the default 4 cuts cycles by at least 1.2x (exp D2dq8, all apps)"),
    ("FPU-in-flight-limited", "added after the sweep (not in the handoff): rerunning at 32 warps x 4 threads with VX_CFG_FPU_QUEUE_SIZE=8 instead of the default 2 cuts cycles by at least 1.2x (exp X5fq8, all apps at 16 and 32 warps x 4 threads)"),
]


def classify(m):
    labels = []
    occ = m["occ_32x16"]
    if occ is not None and occ < 0.8 * 32: labels.append("work-limited")
    lu = m["lane_util_16x4"]
    if lu is not None and lu < 0.75: labels.append("divergence-limited")
    if m["ipc32_t4"] is not None and m["ipc32_t4"] >= 0.80: labels.append("issue-limited")
    i16, i32 = m["idle_t4"].get(16), m["idle_t4"].get(32)
    if i16 is not None and i32 is not None and i32 <= i16 - 5 and (m["s16_32_t4"] or 0) >= 1.10:
        labels.append("latency-limited")
    l2, l32, d2, d32 = m["load_lat_t2_w16"], m["load_lat_t32_w16"], m["idle_t2_w16"], m["idle_t32_w16"]
    if None not in (l2, l32, d2, d32) and l32 >= 2 * l2 and d32 >= d2 - 5:
        h, q = m.get("dc_hit_r_32x16"), m.get("dram_per_kcyc_32x16")
        if h is not None and q is not None and h < 60 and q >= 50: labels.append("memory-limited (corroborated)")
        else: labels.append("load latency rises with T (not memory-bound by cache/DRAM counters)")
    if (m.get("dq8_speedup_16x4") or 0) >= 1.2: labels.append("dispatch-queue-limited")
    if (m.get("fpuq8_speedup_32x4") or 0) >= 1.2: labels.append("FPU-in-flight-limited")
    return labels or ["none of the rules (plateau below IPC 0.8 with no single counter signature)"]


def fmt(v, nd=2, pct=False, x=False):
    if v is None: return "–"
    if pct: return f"{100 * v:.0f}%"
    if x: return f"{v:.2f}x"
    if isinstance(v, float): return f"{v:.{nd}f}"
    return str(v)
