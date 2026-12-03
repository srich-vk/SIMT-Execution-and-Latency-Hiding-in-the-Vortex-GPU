#!/usr/bin/env bash
# Run this node's share of the level-2/3 batch (gen_plans_l2.py) inside a SLURM allocation.
# Usage (from node04): srun -w <node> -c <cpus> --time=90 bash run_node.sh <node> <plan-dir> <workers-default>
# Plans, CSVs and logs stay on the node's local /scratch while running (flock is local); copy back afterwards.
set -u
NODE=$1; PD=$2; NWD=$3
HERE=$(cd "$(dirname "$0")" && pwd)
R=/scratch/sricharan.v/runs/$NODE; mkdir -p "$R"
cp "$PD"/${NODE}_*.txt "$R"/
export START_GAP=0.3
export CCACHE_BASEDIR=/scratch/sricharan.v/vortex   # same SimX config in different build dirs -> cache hits
bash "$HERE/run_sweep2.sh" "$R/${NODE}_def.txt" "$R/res_def.csv" "$NWD" &
if [ "$NODE" = node05 ]; then
  for v in z b zb; do
    ( export LLVM_PATH=/scratch/sricharan.v/llvm_$v BUILD_PREFIX=build_$v
      bash "$HERE/run_sweep2.sh" "$R/${NODE}_$v.txt" "$R/res_$v.csv" 14 ) &
  done
fi
wait
echo "NODE_DONE $NODE $(date)" >> "$R/progress.txt"
