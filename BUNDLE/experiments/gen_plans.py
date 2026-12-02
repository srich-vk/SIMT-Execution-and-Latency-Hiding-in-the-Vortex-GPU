#!/usr/bin/env python3
"""Generate sweep plans from apps.tsv.
Usage: python3 gen_plans.py <phase> > plan.txt
  phase2 : W1 (warps 1..32 @ t4), W2 (warps 1..32 @ t16), T1 (threads 2..32 @ w4), T2 (threads 2..32 @ w16);
           19 unique (W,T) configs, issue width 1, latency 0, exp label E1 (same as the old data, so old rows
           are reused). Long configs (few hardware threads) are split into app groups so several workers
           share them; each group rebuilds SimX in its own build dir (deterministic, so harmless).
Lines are ordered slowest-first (fewest hardware threads first).
"""
import sys, pathlib
HERE = pathlib.Path(__file__).resolve().parent

def apps(include_old=True):
    rows = [l.rstrip("\n").split("\t") for l in open(HERE / "apps.tsv") if l.strip() and not l.startswith("app\t")]
    rows = [r for r in rows if "Phase 3 only" not in r[3]]
    return [r[0] for r in rows if include_old or r[3].find("old app") < 0]

def chunks(lst, n):
    k = max(1, -(-len(lst) // n))
    return [lst[i:i + k] for i in range(0, len(lst), k)]

def phase2():
    cfg = set()
    for w in (1, 2, 4, 8, 16, 32): cfg.add((w, 4)); cfg.add((w, 16))
    for t in (2, 4, 8, 16, 32): cfg.add((4, t)); cfg.add((16, t))
    A = apps()
    out = []
    for w, t in sorted(cfg, key=lambda c: (c[0] * c[1], c)):
        hw = w * t
        groups = 6 if hw <= 4 else 4 if hw <= 8 else 3 if hw <= 32 else 2 if hw <= 64 else 1
        for g in chunks(A, groups):
            out.append(f"E1 {w} {t} 0 1 {','.join(g)}")
    return out

L1APPS = ["chase.cold", "vecadd", "sgemm", "sgemv", "conv3", "mstress"]
SUB = ["vecadd", "sgemm", "sgemv", "relu", "madmax", "conv3", "mstress", "dotproduct", "raycast", "ocl_srad", "diverge_loop"]
WS = (1, 2, 4, 8, 16, 32)
PIN = "cfg=-DVX_CFG_DCACHE_MSHR_SIZE=16,-DVX_CFG_LSU_PENDING_LIMIT=32"

def phase3():
    """L1: added latency x warps (exp E2 as in the old data; lat 0 rows are E1). L1p: same with the
    latency-driven MSHR / LSU-pending growth pinned to the latency-0 values. I1: issue width 2 and 4.
    P4/P7: dcache and memory counter classes. X3: cores (L2 on). X4: dcache size. X5: ibuffer depth.
    X8: problem size at 32x16."""
    A = apps(); out = []
    out += [f"E1 {w} 4 0 1 chase.cold" for w in WS]
    for lat in (400, 200, 100):
        out += [f"E2 {w} 4 {lat} 1 {','.join(L1APPS)}" for w in WS]
    for lat in (0, 400):
        out += [f"L1p {w} 4 {lat} 1 {','.join(L1APPS)} {PIN}" for w in WS]
    for iw in (2, 4):
        for w in (8, 16, 32):
            for g in chunks(A, 2): out.append(f"I1 {w} 4 0 {iw} {','.join(g)}")
    for perf in (4, 7):
        for w, t in ((16, 4), (32, 16), (4, 4)):
            for g in chunks(A, 2): out.append(f"P{perf} {w} {t} 0 1 {','.join(g)} perf={perf}")
    for c in (1, 2, 4):
        for w in (4, 8, 16):
            out.append(f"X3c{c} {w} 4 0 1 {','.join(SUB)} cores={c};l2=1")
    for kb in (8, 64):
        for w, t in ((16, 4), (4, 4)):
            out.append(f"X4d{kb} {w} {t} 0 1 {','.join(SUB)} cfg=-DVX_CFG_DCACHE_SIZE={kb*1024}")
    for ib in (1, 2, 8):
        out.append(f"X5ib{ib} 16 4 0 1 {','.join(SUB)} cfg=-DVX_CFG_IBUF_SIZE={ib}")
    sizes = {"vecadd": ("-n4096", "-n262144"), "relu": ("-n65536", "-n4194304"),
             "dotproduct": ("-n16384", "-n1048576"), "conv3": ("-n128", "-n1024")}
    for tag, i in (("X8s", 0), ("X8l", 1)):
        for w, t in ((32, 16), (4, 4)):
            ov = ";".join(f"args.{a}={v[i]}" for a, v in sizes.items())
            out.append(f"{tag} {w} {t} 0 1 {','.join(sizes)} {ov}")
    out += [f"X8w {w} 4 0 1 chase" for w in (1, 4)]
    out.append("E1 64 4 0 1 vecadd,sgemm")   # does the build accept 64 warps?
    return out

if __name__ == "__main__":
    print("\n".join({"phase2": phase2, "phase3": phase3}[sys.argv[1]]()))
