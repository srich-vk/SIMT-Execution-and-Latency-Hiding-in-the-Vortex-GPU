#!/usr/bin/env python3
"""Merge the level-2/3 batch from the node copies (l2runs/<node>/) into results_l2.csv and results_l2.csv.perf.jsonl.
Kept: res_def.csv (all nodes), res_z.csv (Zicond off), res_rerun.csv (watchdog reruns; a PASS rerun replaces the
FAIL row with the same key). Dropped: res_b.csv / res_zb.csv (-vortex-branch-divergence=0 disables divergence
handling, see NOTES 3 Dec). Key = exp,app,warps,threads,latency,issue_width; duplicate keys are an error."""
import csv, json, glob, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
R = HERE / "l2runs"
files = sorted(glob.glob(str(R / "node0*/res_def.csv"))) + sorted(glob.glob(str(R / "node0*/res_z.csv")))
reruns = sorted(glob.glob(str(R / "rerun/res_rerun.csv")))
files += sorted(glob.glob(str(R / "q2/res_q2.csv")))   # lane sweep with FPU_QUEUE_SIZE pinned to 2
key = lambda r: (r["exp"], r["app"], r["warps"], r["threads"], r["latency"], r["issue_width"])
rows, perf, hdr = {}, {}, None

def load(f, replace=False):
    global hdr
    rd = list(csv.DictReader(open(f)))
    if rd: hdr = list(rd[0].keys())
    pj = {}
    for l in open(f + ".perf.jsonl"):
        d = json.loads(l); pj[(d["exp"], d["app"], str(d["warps"]), str(d["threads"]), str(d["latency"]), str(d["issue_width"]))] = d
    for r in rd:
        k = key(r) + ((f,) if r["exp"] == "G0" else ())   # the gate runs once per node
        if k in rows and not replace: sys.exit(f"duplicate key {k} in {f}")
        if replace and k in rows and r["status"] != "PASS": continue
        rows[k] = r; perf[k] = pj.get(k[:6])

for f in files: load(f)
for f in reruns: load(f, replace=True)
out = HERE / "results_l2.csv"
with open(out, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=hdr); w.writeheader(); w.writerows(rows.values())
with open(str(out) + ".perf.jsonl", "w") as fh:
    for k in rows:
        if perf[k]: fh.write(json.dumps(perf[k]) + "\n")
st = {}
for r in rows.values(): st[r["status"]] = st.get(r["status"], 0) + 1
print(f"{len(rows)} rows -> {out}; status {st}")
g0 = [r["cycles"] for r in rows.values() if r["exp"] == "G0"]
print("G0 (vecadd 4x4) cycles on each node:", g0)
