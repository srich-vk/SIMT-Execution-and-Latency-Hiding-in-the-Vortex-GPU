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

**Latest (3 Dec): workload sweep and study of all questions.** Start with `NOTES.md` (what was run, every decision and deviation), then:
- `report/simx_workloads.pdf` — 27 stock Vortex kernels in 8 classes × warps/threads (results.csv now holds 1,263 runs, 1,248 passing, including the 170 rows from 2 Dec): per-app scaling panels and table, a counter-only limiter classification, holds / does not hold for the four earlier findings, latency, issue width, cores, cache and problem-size experiments, and the mechanism behind each result. Built by `scripts/wl_report.py` from `experiments/results.csv`.
- `report/microarchitecture.md` — how SimX schedules warps, executes, tracks dependencies and handles divergence, with file:line citations checked in three adversarial rounds.
- `report/answer_sheets.md` and `data/question_methods.csv` — every question in the graph with its study method (SimX run, Vortex source, literature, reasoning), status, evidence ids and remaining gap. The starred questions 4.5 and 5.2 come first.
- New evidence: `evidence/evidence_measurements.jsonl` M-011..M-030 and `evidence/evidence_prior_work_4.jsonl` (112 retrieved, re-checked literature items for thin questions); the evidence page is rebuilt.
- Environment for a Rocky 8 node without sudo: `experiments/setup_node04.sh`, `experiments/env_node04.sh`. Sweep driver: `experiments/run_sweep2.sh` with `experiments/apps.tsv`.

**Open decision:** the survey outline (HANDOFF §8 step 4). The approach (middle ground) and SimX runs were decided on 2 Dec.
