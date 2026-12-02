#!/usr/bin/env python3
"""Assemble the per-question study map and answer sheets.
Inputs : data/question_methods_draft.csv (method map), reviews/answer_sheets_raw.json (reviewed answer rows per
         cluster), evidence/*.jsonl (to validate every cited id), data/clusters.json, data/question_tree_with_ids.txt
Outputs: data/question_methods.csv (one row per question: method, study item, status, evidence ids, gap)
         report/answer_sheets.md (grouped by cluster, starred questions 4.5 and 5.2 first)"""
import csv, json, glob, re, pathlib, collections
ROOT = pathlib.Path(__file__).resolve().parent.parent
Q = {}
for l in open(ROOT / "data/question_tree_with_ids.txt"):
    m = re.match(r"\s*\[([\d.]+)\]\s*(.*)", l)
    if m: Q[m.group(1)] = m.group(2)
EV = {}
for f in glob.glob(str(ROOT / "evidence/*.jsonl")):
    for l in open(f):
        if l.strip():
            e = json.loads(l); EV[e["eid"]] = e
meth = {r["id"]: r for r in csv.DictReader(open(ROOT / "data/question_methods_draft.csv"))}
raw = json.load(open(ROOT / "reviews/answer_sheets_raw.json"))
clusters = {c["id"]: c for c in json.load(open(ROOT / "data/clusters.json"))}
rows, bad_cites, missing = {}, [], []
cl_of = {q: cid for cid, c in clusters.items() for q in c["members"]}
for sheet in raw:
    for r in sheet["rows"]:
        cites = sorted(set(r["evidence_ids"]) | set(re.findall(r"\[([A-Z]+\d*[A-Z]?-?[A-Z]?\d+[a-z]?)\]", r["answer"])))
        for c in cites:
            if c not in EV: bad_cites.append((r["id"], c))
        r["evidence_ids"] = [c for c in cites if c in EV]
        rows[r["id"]] = r
qs = [q for q in Q if q != "0"]
missing = [q for q in qs if q not in rows]
key = lambda s: [int(x) for x in s.split(".")]
with open(ROOT / "data/question_methods.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["id", "question", "cluster", "method_primary", "method_secondary", "experiment_family", "study_item",
                "status", "method_used", "evidence_ids", "n_evidence", "measurement_ids", "gap"])
    for q in sorted(qs, key=key):
        m, r = meth.get(q, {}), rows.get(q, {})
        ids = r.get("evidence_ids", [])
        w.writerow([q, Q[q], cl_of.get(q, ""), m.get("method_primary", ""), m.get("method_secondary", ""), m.get("families", ""),
                    m.get("study_item", ""), r.get("status", "missing"), r.get("method_used", ""), " ".join(ids), len(ids),
                    " ".join(i for i in ids if i.startswith("M-")), r.get("gap", "")])
st = collections.Counter(rows[q]["status"] for q in qs if q in rows)
out = ["# Answer sheets: all questions of \"What should an ideal GPU scheduler look like?\"", "",
       "Each answer rests only on cited evidence items (ids in brackets; texts in `evidence/*.jsonl`, browsable in "
       "`viz/scheduler_evidence_graph.html`). V = Vortex source, S/P = project statement and MICRO'21 paper, "
       "W* = prior work, M = our SimX measurements. Status: answered / partial / not answerable here.",
       "Method: one writer agent per cluster, then an adversarial reviewer checked every citation against the evidence "
       "text, then a fixer applied the corrections (review trail: `reviews/answer_sheets_raw.json`). Generated 3 Dec 2026 "
       "by `scripts/build_answers.py`.", "",
       f"Status counts: " + ", ".join(f"{k} {v}" for k, v in st.most_common()) + f" (of {len(qs)} questions).", ""]
if missing: out.append(f"**Missing rows:** {', '.join(missing)}\n")
if bad_cites: out.append(f"**Citations removed because the id does not exist:** {', '.join(f'{q}:{c}' for q, c in bad_cites)}\n")
def row_md(q):
    r = rows.get(q)
    if not r: return f"- **[{q}] {Q[q]}** — (no row)"
    gap = "" if r["gap"].strip().lower() in ("none", "") else f" *Gap:* {r['gap']}"
    return f"- **[{q}] {Q[q]}** — *{r['status']}* ({r['method_used']}). {r['answer']}{gap}"
out.append("## Starred focus questions"); out.append("")
for q in ("4.5", "4.5.1", "4.5.2", "4.5.3", "4.5.4", "5.2", "5.2.1", "5.2.2", "5.2.3", "5.2.4"):
    out.append(row_md(q))
out.append("")
for cid in sorted(clusters, key=lambda c: int(c[1:])):
    c = clusters[cid]
    out.append(f"## {cid} {c['name']} ({len(c['members'])} questions)"); out.append("")
    for q in sorted(c["members"], key=key): out.append(row_md(q))
    out.append("")
(ROOT / "report/answer_sheets.md").write_text("\n".join(out))
print("status:", dict(st), "missing:", missing, "bad cites:", len(bad_cites))
print("questions with a measurement cited:", sum(1 for q in qs if q in rows and any(i.startswith("M-") for i in rows[q]["evidence_ids"])))
