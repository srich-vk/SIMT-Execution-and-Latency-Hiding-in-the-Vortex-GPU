# Survey structure (agreed 3 Dec 2026)

Five nested levels. Each later level is judged inside the constraints of the earlier ones, so every conclusion is stated as "under envelope X, for workload mix Y".

## Level 1. PPA envelope: high-performance edge vs datacenter

This sets the boundary conditions, not a comparison of architectures:
- power cap;
- area and cost budget;
- performance target.

Evidence:
- **The envelopes** come from published figures for real parts: measured power, die area and sustained throughput, not TDP divided by peak.
- **Design points inside an envelope** are evaluated with synthesized area and power from Vortex.

## Level 2. Efficient execution approach: SIMD vs SIMT

Done in this order:
1. **Literature**, gathered systematically (`lit_protocol_level2.md`).
2. **Experiments** only where Vortex can fill a gap the literature leaves, for example:
   - warp size vs physical lanes;
   - reconvergence stack vs predication;
   
   each with synthesized area and power.
3. **Conclusion**, stated per level-1 envelope and per workload type.

## Level 3. Design question: dGPU vs iGPU

What changes when the GPU shares die, package and memory with the CPU, instead of sitting behind PCIe with its own memory:
- **memory:** shared LPDDR (more capacity, less bandwidth) vs dedicated GDDR/HBM;
- **data movement:** zero-copy vs explicit copies over the link;
- **CPU interaction:** launch and synchronization latency;
- **power and thermal budget:** shared or separate;
- **coherence.**

End-to-end time:

T = t_launch + bytes_moved / link_bandwidth + t_kernel

A dGPU wins only when its faster kernel outweighs the transfer and launch costs. That depends on reuse (operations per byte moved) and kernel size, so the answer differs by workload type.

## Level 4. General-purpose vs application-specific

### Workload description

Each workload w is described by a feature vector x(w):

| Symbol | Feature |
|---|---|
| I | arithmetic intensity |
| P | available parallelism (work / span) |
| d | lane loss to divergence |
| r | reuse (working set relative to cache) |
| s | synchronization frequency |
| F | footprint |

### Performance model

The model of design D on workload w combines roofline, Little's law and lane efficiency. It is fitted and validated against the Vortex measurements:

Perf(D, w) ≈ min( Peak(D)·η(d),  BW(D)·I,  concurrency(D, w) / latency(D) )

### General-purpose ideal

The design that maximizes expected normalized performance over a workload distribution p(w), within the level-1 envelope:

D_GP = argmax_D  E_{w~p} [ log( Perf(D, w) / Perf(D*_w, w) ) ]

- D*_w is the best design for w alone.
- The expression is the log of the geometric mean of normalized performance.

### Statistical evidence

- worst case and percentiles, not only the mean;
- bootstrap confidence intervals over the workload set;
- paired tests across workloads between candidate designs (Wilcoxon signed-rank on log ratios);
- sensitivity to the weights in p.

### Application-specific designs

When p is concentrated on one domain (ML, graphics, scientific computing), the result is that domain's best design, D*_domain:
- **cost of generality** = Perf(D_GP) / Perf(D*_domain) on that domain;
- **cost of specialization** = what D*_domain loses on all other domains.

### Workload types as coordinates

Domains are mixtures of these types.

| Type | Description | Example applications | Resource that pays |
|---|---|---|---|
| A | dense regular compute | dense neural-network layers, batched GEMM, convolution | FP units and pipeline |
| B | bandwidth-bound streaming | matrix–vector (batch-1 inference), elementwise layers, image filters | memory bandwidth |
| C | latency-bound irregular | graph analytics, sparse linear algebra, hashing and joins | cache and outstanding misses |
| D | control-divergent | ray tracing, tree traversal, branchy simulation | divergence handling |
| E | synchronization-heavy | reductions, sorting, scans, dynamic-programming wavefronts | synchronization |
| F | small or low-parallelism | interactive and real-time work at small inputs | low fixed overhead |
| G | capacity-bound | very large models and datasets | not measured yet |

Approximate domain mixes:
- ML: mostly A and B;
- graphics: D, B and A;
- scientific computing: A, B and E.

### First small instance

`report/simx_workloads.pdf` §9 already applies this method on a small scale (performance only):
- 22 kernels × 18 warp × thread configurations;
- the shared configuration with the lowest regret;
- each kernel's loss against its own best configuration, up to 1.31×.

## Level 5. When there isn't much parallelism to extract

### Three causes, which interact

- **Inherent:** the algorithm's dependence structure caps parallelism (wavefront DP, narrow BFS frontier, small inputs).
  - Bound: speedup ≤ min(processors, work / span).
- **Implementation:** the parallelism exists but the code doesn't expose it. Examples:
  - fixed 16-thread work-groups;
  - serial launches;
  - one-row-per-thread sgemv, capped at 256 threads;
  - uncoalesced accesses.
- **Interference:** adding parallelism raises contention, so effective parallelism falls. Examples:
  - cache thrashing (mstress gets slower beyond 8 warps);
  - port and bank conflicts (sgemv's dcache request limit).

### Link through Little's law

The concurrency needed is latency × throughput.
- If the available concurrency is lower, the machine idles.
- Forcing more raises latency through contention, which feeds back on itself.

### Dependence on levels 1–4

- **Tight PPA envelope:** affords fewer thread contexts.
- **dGPU vs iGPU:** low-parallelism work may never repay a dGPU offload, so it stays on the CPU or iGPU.
- **General-purpose vs application-specific:** a general-purpose design must tolerate such work; an application-specific one can assume it away.

### Telling the causes apart with counters

| Counter signature | Likely cause |
|---|---|
| low occupancy | inherent or work-limited |
| high idle at full occupancy | latency or a structure limit |
| miss rate rising with warps | interference |
| low lane utilization | divergence |
