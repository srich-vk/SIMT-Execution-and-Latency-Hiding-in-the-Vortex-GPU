#!/usr/bin/env python3
"""Rebuild the clusters, layouts and the interactive page from the data files.

Usage (from the bundle root):
    python3 scripts/build_viz.py
Inputs : data/question_graph.json, evidence/*.jsonl, viz/template.html
Outputs: data/clusters.json (recomputed), viz/scheduler_evidence_graph.html
Needs  : Python 3.10+, networkx >= 3.0, numpy  (pip install networkx numpy)

Method (same as the published page):
  * Graph = 149 cross-links (weight 1.0) + tree parent-child edges (weight 0.3), root excluded.
  * Louvain communities, resolution 0.4, best modularity over seeds 0..29.
  * Cluster names are human labels kept in NAMES below (by cluster size order).
"""
import itertools, json, math, collections, pathlib
import networkx as nx
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAMES = ["Objectives and workload variety", "Change over time and adaptation", "Levels, scale and evaluation",
         "Memory, budget and the programmer", "Purpose, useful work and the unit of execution",
         "Sharing, waiting and worst cases", "Static versus run-time knowledge",
         "Latency hiding, divergence and returns", "Weighing goals on one scale"]
BRANCHES = ['Purpose', 'Measure', 'Limits', 'Work', 'Decide', 'Know', 'Evaluate', 'Ideal?']
key = lambda i: [int(x) for x in i.split('.')]

g = json.load(open(ROOT / 'data/question_graph.json', encoding='utf-8'))
N = {n['id']: n for n in g['nodes'] if n['id'] != '0'}
tree = [(e['parent'], e['child']) for e in g['tree_edges'] if e['parent'] != '0']

G = nx.Graph()
G.add_nodes_from(N)
for l in g['links']:
    G.add_edge(l['src'], l['dst'], weight=1.0)
for p, c in tree:
    if not G.has_edge(p, c):
        G.add_edge(p, c, weight=0.3)

best = None
for seed in range(30):
    C = nx.community.louvain_communities(G, weight='weight', resolution=0.4, seed=seed)
    q = nx.community.modularity(G, C, weight='weight')
    if best is None or q > best[0]:
        best = (q, C)
C = [sorted(c, key=key) for c in sorted(best[1], key=len, reverse=True)]
cl = {x: i for i, c in enumerate(C) for x in c}
K = len(C)
print(f'clusters: {K}, sizes {[len(c) for c in C]}, modularity {best[0]:.3f}')
names = NAMES if K == len(NAMES) else [f'Cluster {i}' for i in range(K)]

# inter-cluster ties
inter, tinter = collections.Counter(), collections.Counter()
for l in g['links']:
    a, b = cl[l['src']], cl[l['dst']]
    if a != b: inter[tuple(sorted((a, b)))] += 1
for p, c in tree:
    a, b = cl[p], cl[c]
    if a != b: tinter[tuple(sorted((a, b)))] += 1

# ring order for the cluster map: maximise ties between neighbours
W = np.zeros((K, K))
for (a, b), w in tinter.items(): W[a][b] += w; W[b][a] += w
for (a, b), w in inter.items(): W[a][b] += 3 * w; W[b][a] += 3 * w
order = max(((0,) + p for p in itertools.permutations(range(1, K))),
            key=lambda o: sum(W[o[i]][o[(i + 1) % K]] for i in range(K)))
ang = {i: -math.pi / 2 + 2 * math.pi * pos / K for pos, i in enumerate(order)}

# per-cluster layouts (zoom view), stretched to fill [-1, 1] on each axis
zoom = {}
for i, c in enumerate(C):
    pos = nx.spring_layout(G.subgraph(c), weight='weight', seed=3, k=1.2 / math.sqrt(len(c)), iterations=400)
    A = np.array([pos[x] for x in c]); A = A - A.mean(0)
    A[:, 0] /= (np.abs(A[:, 0]).max() or 1); A[:, 1] /= (np.abs(A[:, 1]).max() or 1)
    for x, (u, v) in zip(c, A): zoom[x] = (float(u), float(v))

# all-questions layout: cluster discs placed by a spring layout of the cluster graph, then de-overlapped
CG = nx.Graph(); CG.add_nodes_from(range(K))
for i in range(K):
    for j in range(i + 1, K):
        if W[i][j]: CG.add_edge(i, j, weight=W[i][j])
bestP = None
for seed in range(40):
    mp = nx.spring_layout(CG, weight='weight', seed=seed, k=1.4, iterations=800)
    P = np.array([mp[i] for i in range(K)])
    dmin = min(np.linalg.norm(P[i] - P[j]) for i in range(K) for j in range(i + 1, K))
    if bestP is None or dmin > bestP[0]: bestP = (dmin, P)
P = bestP[1]; P = (P - P.min(0)) / (P.max(0) - P.min(0))
rad = np.array([0.075 * math.sqrt(len(c) / 25) for c in C]); cen = P * 0.8 + 0.1
for _ in range(600):
    for a in range(K):
        for b in range(a + 1, K):
            v = cen[a] - cen[b]; dist = np.linalg.norm(v) + 1e-9; need = (rad[a] + rad[b]) * 1.45
            if dist < need: p = (need - dist) / 2 * v / dist; cen[a] += p; cen[b] -= p
cen = cen - (cen - rad[:, None]).min(0); span = (cen + rad[:, None]).max(0)

xdeg = collections.Counter()
for l in g['links']: xdeg[l['src']] += 1; xdeg[l['dst']] += 1
M = [[0] * 8 for _ in range(K)]
for x in N: M[cl[x]][int(x.split('.')[0]) - 1] += 1

def load(p): return [json.loads(l) for l in open(ROOT / p, encoding='utf-8') if l.strip()]
EV, notes = [], [''] * K
for e in load('evidence/evidence_vortex.jsonl'):
    EV.append({'i': e['eid'], 's': 'V', 'k': e['kind'], 'f': e['fact'], 'src': e['source'], 'v30': e.get('v30') or '', 'q': e['bears_on']})
for e in load('evidence/evidence_statement_and_paper.jsonl'):
    if e['kind'] == 'UNNAMED':
        notes[int(e['fact'].split('Cluster C')[1][0])] = e['fact']; continue
    EV.append({'i': e['eid'], 's': 'P' if e['kind'] == 'PAPER' else 'S', 'k': e['kind'], 'f': e['fact'], 'src': e['source'], 'v30': '', 'q': e['bears_on']})

for p in sorted((ROOT / "evidence").glob("evidence_prior_work_*.jsonl")):
    for e in load(p.relative_to(ROOT)):
        s = "V" if e.get("kind") != "PRIOR" and "Vortex" in e.get("work", "") else "W"
        src = (e.get("work", "") + " · " + e.get("source", "") + (" · " + e["url"] if e.get("url") else "") + (" (abstract only)" if e.get("access") == "abstract" else ""))
        EV.append({"i": e["eid"], "s": s, "k": e.get("kind", "PRIOR"), "f": e["fact"], "src": src, "v30": "", "q": e["bears_on"]})

# measurement layer: our SimX results (step 5 on the page)
mp = ROOT / "evidence/evidence_measurements.jsonl"
if mp.exists():
    for e in load(mp.relative_to(ROOT)):
        EV.append({"i": e["eid"], "s": "M", "k": "MEASURE", "f": e["fact"], "src": e["source"], "v30": "", "q": e["bears_on"]})

# relinks: extra question links for existing evidence items, each with a stated reason (evidence/relinks_*.csv)
import csv
byEid = {e['i']: e for e in EV}
for p in sorted((ROOT / "evidence").glob("relinks_*.csv")):
    for r in csv.DictReader(open(p, encoding='utf-8')):
        e = byEid[r['eid']]
        if r['add_question'] not in e['q']:
            e['q'] = e['q'] + [r['add_question']]

data = {
    'branches': BRANCHES,
    'clusters': [{'name': names[i], 'n': len(c), 'a': round(ang[i], 4)} for i, c in enumerate(C)],
    'inter': [[a, b, w] for (a, b), w in sorted(inter.items())],
    'treeInter': [[a, b, w] for (a, b), w in sorted(tinter.items())],
    'nodes': [{'id': x, 't': N[x]['text'], 'd': N[x]['depth'], 'c': cl[x], 'k': xdeg[x],
               'fx': round(float((cen[cl[x]][0] + zoom[x][0] * rad[cl[x]]) / span[0]), 4),
               'fy': round(float((cen[cl[x]][1] + zoom[x][1] * rad[cl[x]]) / span[1]), 4),
               'zx': round(zoom[x][0], 4), 'zy': round(zoom[x][1], 4)} for x in sorted(N, key=key)],
    'links': [[l['src'], l['dst'], {'NEEDS': 0, 'TRADEOFF': 1, 'SAME': 2}[l['type']]] for l in g['links']],
    'tree': [[p, c] for p, c in tree],
    'matrix': M,
    'internal': [sum(1 for l in g['links'] if cl[l['src']] == i and cl[l['dst']] == i) for i in range(K)],
    'ev': EV, 'clNote': notes,
}
json.dump([{'id': f'C{i}', 'name': names[i], 'size': len(c), 'members': c, 'statement_note': notes[i]} for i, c in enumerate(C)],
          open(ROOT / 'data/clusters.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
s = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
html = (ROOT / 'viz/template.html').read_text(encoding='utf-8').replace('__DATA__', s)
(ROOT / 'viz/scheduler_evidence_graph.html').write_text(html, encoding='utf-8')
print('wrote viz/scheduler_evidence_graph.html and data/clusters.json')
