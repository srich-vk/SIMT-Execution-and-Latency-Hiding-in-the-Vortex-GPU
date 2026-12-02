# ACA survey bundle — start here

**Open first:** `viz/scheduler_evidence_graph.html` in a browser. Use the five step buttons at the top to see the questions alone, then with facts from the latest Vortex source, then with the project statement and the 2021 paper. Click a cluster or a question to see its links and evidence (each with its file:line or paper section).

**Then read:** `HANDOFF.md` — what we built, how, the user's working rules, open decisions, and next steps. Give it to any agent picking up the work.

**What's here, briefly**
- `data/` — the 222-question tree, the 149 links between questions, and the 9 clusters.
- `evidence/` — evidence: 129 facts from latest Vortex (master, 1 Dec 2026), 91 items from the project statement and the MICRO 2021 paper, 141 + 24 prior-work items, 5 relinks, and 10 measurement items from our SimX runs.
- `reviews/` — raw agent outputs and the adversarial review decisions, for traceability.
- `inputs/` — the assigned statement and the earlier SIMT survey handoff.
- `scripts/build_viz.py` — rebuilds the clusters and the page from the data; `scripts/make_figures.py` and `scripts/build_report.py` rebuild the results report from `experiments/*.csv`.
- `experiments/` — sweep plans, drivers, results CSVs and run logs; `report/` — results report (PDF/HTML) and figures.

**Latest (2 Dec, evening):** `report/simx_results.pdf` has the complete SimX results (187 runs, incl. a divergence sweep) and the research update. The evidence page now has a step 5 (our measurements) and covers 220 of 221 questions. Summary in `HANDOFF.md` §11.

**Open decision:** the survey outline (HANDOFF §8 step 4). The approach (middle ground) and SimX runs were decided on 2 Dec.
