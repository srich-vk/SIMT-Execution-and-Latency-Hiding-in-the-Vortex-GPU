# Literature protocol, level 2: SIMD vs SIMT

**Purpose.** Each study is a source of three things:
1. **A claim**, its conclusion.
2. **An experimental design**: what it varied, what it held fixed, its workloads and its metrics.
3. **A way to re-test that claim on Vortex.**

The literature tells us which experiments to run on Vortex and what result to expect. Our own runs then reach, or contradict, the same conclusion.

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
- **RQ4.** How do existing GPUs, from early to current, organize execution? Coverage:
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

**Include, across all years:**
- comparisons of execution organizations or mechanisms from §2, reporting performance, and energy, power or area where available;
- performance-only studies, as full members of the evidence;
- GPU-class vector designs (vector-fetch, vector-thread, GPU vector ISAs) as the "SIMD" side of RQ1;
- CPU vector machines (Cray-style lanes and chaining, Ara/Spatz, AVX-class) where they supply mechanisms or experimental designs, tagged "CPU-class";
- existing GPUs, using:
  - vendor architecture documents (whitepapers, programming guides, ISA manuals);
  - independent microbenchmark and dissection studies;
  - reverse-engineering documentation, tagged "secondary".

**Exclude:**
- studies without a stated baseline or platform;
- secondary summaries when the primary source is available;
- anything not retrieved in full, unless marked "abstract only" and never used for a number.

## 4. Sources and search

### Databases

- ACM Digital Library
- IEEE Xplore
- arXiv
- dblp, for venue sweeps
- Google Scholar, for forward citations

### Venues to sweep, from the earliest proceedings to 2026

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
| Claim | the study's conclusion in one sentence, with its conditions |
| Varied / held fixed | independent variables; controlled variables |
| Vortex test | how to re-test the claim on Vortex: config knob, new kernel, compiler flag, RTL change, or synthesis/power run; the Vortex files involved |
| Feasibility | direct (knobs only) / needs new kernel / needs RTL change / not possible on Vortex (why) |
| Expected observable | which Vortex counters or metrics would show the same effect, and its expected direction |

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
- **Gaps** are empty cells, or cells with only low-grade evidence.
- **Experiment cards.** Each claim with a feasible Vortex test becomes one card: the claim, the Vortex setup, the expected observable and the source studies. Gaps add cards of their own. The cards, ranked by how many claims each one tests and by feasibility, become the Vortex experiment plan. Experiments run only after the map and the cards are reviewed.

## 9. Process and outputs

- **Gathering:** two gatherers per search block, then an adversarial reviewer who re-retrieves each source and checks every extracted number against it. This is the bundle's established process.
- **Outputs:**
  - `evidence/evidence_level2_simd_simt.jsonl`, same schema as the other evidence files plus the §6 fields and the §7 grade;
  - `reviews/level2_screening_log.csv`;
  - `reviews/level2_review.jsonl`;
  - `report/level2_evidence_map.md`.
- **Rule:** nothing is cited from memory. Industry facts come only from vendor documents.

## 10. Decisions (3 Dec)

1. **Years:** from early SIMD/vector machines to the most recent work.
2. **Performance-only studies:** included.
3. **SIMD side:** GPU-class vector designs are included; CPU vector machines are included as "CPU-class" sources of mechanisms and designs.
4. **Existing GPUs:** in scope, as RQ4.

## 11. Search blocks

Each block gets two gatherers with different angles:
- **Gatherer A:** databases and venue sweeps.
- **Gatherer B:** snowballing from seeds and citations, plus vendor and dissection documents.

Then one adversarial reviewer per block.

| Block | Topic | Examples |
|---|---|---|
| B1 | Foundations and lineage | vector machines, SIMD arrays, the first SIMT GPUs, the first divergence mechanisms |
| B2 | Head-to-head SIMT vs SIMD/vector and hybrids | RQ1 |
| B3 | Organization within SIMT | warp width, temporal SIMT, divergence mechanisms, scalarization, front end (RQ2) |
| B4 | Existing GPUs, early to current | vendor documents and dissection studies (RQ4) |
| B5 | Energy and area of SIMT and vector execution | power models, where control overhead goes; supplies the perf/W side of the Vortex experiments |
