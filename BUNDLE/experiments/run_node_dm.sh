#!/usr/bin/env bash
# Decision-matrix batch: run this node's plan from dmplans/ (see scripts/decision_matrix.py). Usage: run_node_dm.sh <node> <workers>
set -u
NODE=$1; NW=$2; HERE=$(cd "$(dirname "$0")" && pwd)
R=/scratch/sricharan.v/runs_dm/$NODE; mkdir -p "$R"; cp "$HERE/dmplans/${NODE}_def.txt" "$R/"
export START_GAP=0.3 CCACHE_BASEDIR=/scratch/sricharan.v/vortex
bash "$HERE/run_sweep2.sh" "$R/${NODE}_def.txt" "$R/res_dm.csv" "$NW"
echo "NODE_DONE $NODE $(date)" >> "$R/progress.txt"
