# Literature protocol, level 2: SIMD vs SIMT (draft for review, no searching done yet)

## 1. Research questions

- **RQ1.** Under matched conditions, how do SIMT execution and explicit SIMD/vector execution compare in performance, energy and area?
- **RQ2.** Within SIMT hardware, how do the main organization choices trade performance against energy and area?
  - warp width;
  - spatial vs temporal lanes;
  - how divergence is handled;
  - a scalar/uniform path;
  - front-end sharing.
- **RQ3.** How do these answers change:
  - with the PPA envelope (edge vs datacenter, level 1);
  - with the workload type (A–F, level 4)?
- **RQ4.** How do current industry GPUs organize execution? Coverage:
  - NVIDIA warps;
  - AMD wave32/wave64 on SIMD units;
  - Apple SIMD-groups;
  - Intel Xe SIMD8/16/32;
  - Arm Mali and Qualcomm Adreno, where documented.
  
  Does vendor terminology hide the same underlying model?

## 2. Definitions used for screening

- **SIMT:** scalar per-thread programs, grouped by hardware into warps or wavefronts, run on SIMD lanes with per-lane masks.
- **Explicit SIMD/vector:** the compiler or programmer sees vectors. Examples: AVX, RISC-V V, Ara/Spatz, GPU vector ISAs.
- **Mechanisms in scope:**
  - reconvergence (IPDOM stack);
  - predication / if-conversion;
  - independent thread scheduling (per-thread PCs);
  - dynamic warp formation and compaction;
  - variable-width and temporal SIMT;
  - scalarization / uniform datapaths;
  - vector-thread hybrids;
  - dataflow/CGRA execution of SIMT code (as a boundary case).

## 3. Inclusion and exclusion

**Include a study if all of these hold:**
- it compares at least two execution organizations or mechanisms from §2;
- it reports performance and at least one of energy, power or area;
- it states its platform (silicon, RTL/FPGA, or a named simulator), baseline and workloads.

**Also include** vendor architecture documents (whitepapers, programming guides, ISA manuals) for RQ4 only, as descriptive evidence.

**Exclude:**
- performance-only studies (they can be kept as supporting evidence for RQ2 only, marked so);
- studies without a stated baseline;
- secondary summaries when the primary source is available;
- anything not retrieved in full text, unless marked "abstract only" and never used for a number.

## 4. Sources and search

### Databases

- ACM Digital Library
- IEEE Xplore
- arXiv
- dblp, for venue sweeps
- Google Scholar, for forward citations

### Venues to sweep, 2007–2026

ISCA, MICRO, HPCA, ASPLOS, ISPASS, PACT, ICS, CF, IISWC, ICCD, DAC, TACO, IEEE TC, TVLSI, IEEE Micro, CAL.

### Search strings

To be adapted per database:
1. ("SIMT" OR "GPGPU" OR "warp") AND ("vector processor" OR "SIMD" OR "vector-thread") AND ("energy" OR "area" OR "efficiency")
2. ("branch divergence" OR "warp divergence" OR "reconvergence") AND ("energy" OR "area")
3. ("warp width" OR "variable warp" OR "SIMD width") AND GPU
4. ("scalarization" OR "uniform" OR "affine") AND (GPU OR SIMT)
5. ("RISC-V" AND ("GPU" OR "SIMT") AND ("vector" OR "RVV"))

### Seeds for backward and forward snowballing

From Adithya's handoff list; each to be re-verified, none cited until retrieved:
- Maven (ISCA'11)
- "Threads or Vectors?" (CF'26)
- Ara2 (IEEE TC'24)
- Ventus (ICCD'24 / TVLSI'25)
- VWS (ISCA'15)
- DWS (ISCA'10)
- DICE
- SIMTight (ICCD'24)
- DARSIE (ASPLOS'20)
- the Vortex MICRO'21 paper

### Stopping rule

Snowballing stops when two consecutive rounds add no new study that meets the inclusion criteria.

## 5. Screening

1. **Title and abstract.** Two independent screeners; disagreements go to full text.
2. **Full text.** Apply §3 and record the reason for every exclusion.
3. **Log.** Every candidate is recorded with its decision: id, title, source, stage, decision, reason.

## 6. Data extracted per included study

One record per comparison reported, not per paper:

| Field | Content |
|---|---|
| Citation | full citation, DOI or URL, access level |
| What is compared | organizations or mechanisms (§2 terms), and what is held equal |
| Platform | silicon / RTL / FPGA / simulator (which) |
| Process and clock | process node and clock, if any |
| Memory system | whether it is matched across the compared designs |
| Workloads | each mapped to type A–F; suite and input sizes |
| Metrics | names and definitions as the paper gives them: time, cycles, useful ops/s, energy/op, power, area, perf/W, perf/mm², lane utilization |
| Results | numbers exactly as stated, with table, figure or section reference |
| Envelope | what the paper targets (edge/embedded, datacenter, unspecified); scale (lanes, cores, area, power) |
| Limitations | the authors' own stated limitations |

## 7. Quality and fairness grading per comparison

| Criterion | Question | Score |
|---|---|---|
| Same process node, or normalized? | | 0 / 1 |
| Same memory system? | | 0 / 1 |
| Same workloads and inputs on both sides? | | 0 / 1 |
| Metric comparable across models? | IPC across different execution models does not count; useful ops/s, time and energy do | 0 / 1 |
| Energy from a power model or measurement? | | 0 / 1 |
| Strong baseline? | Not a deliberately weak or default configuration | 0 / 1 |
| Evidence level | silicon > RTL/FPGA > cycle-level simulator > analytical | |

The grade is reported next to every number used. Grade 0–2 results are never used alone for a conclusion.

## 8. Synthesis

- **Evidence map.** Rows: comparison type (RQ1/RQ2 mechanism). Columns: workload type A–F. Each cell lists studies, metric, direction and grade.
- **No averaging of numbers across studies** with different platforms or metrics. Cross-study statements are about direction and conditions only.
- **Conclusions** state the envelope and workload type they hold for. Disagreements between studies are reported with their differing conditions, not resolved by vote.
- **Gaps** (empty cells, or cells with only low-grade evidence) become the candidate Vortex experiments, which run only after this map exists.

## 9. Process and outputs

- **Gathering:** two gatherers per search block, then an adversarial reviewer who re-retrieves each source and checks every extracted number against it. This is the bundle's established process.
- **Outputs:**
  - `evidence/evidence_level2_simd_simt.jsonl`, same schema as the other evidence files plus the §6 fields and the §7 grade;
  - `reviews/level2_screening_log.csv`;
  - `reviews/level2_review.jsonl`;
  - `report/level2_evidence_map.md`.
- **Rule:** nothing is cited from memory. Industry facts come only from vendor documents.

## 10. Questions for you before starting

1. **Year range:** is 2007 onward right? It starts with the first SIMT divergence papers.
2. **Performance-only studies:** should they be kept as supporting evidence for RQ2, or excluded entirely?
3. **CPU vector processors** (Ara, Spatz, AVX): should they count as the "SIMD" side of RQ1, or should RQ1 only include GPU-class vector designs?
4. **RQ4 (industry GPUs):** in scope, or a separate short section?
