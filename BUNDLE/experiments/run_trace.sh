#!/usr/bin/env bash
# Time-resolved trace of one run (exp X7): SimX debug build at trace level 3, streamed through a filter so only
# the per-instruction "pipeline issue" events (cycle, warp, thread mask, PC, unit) and the PERF/PASS lines are kept,
# gzip-compressed. The full level-3 log is ~2 KB per instruction and is never written to disk.
# Usage: run_trace.sh <worker-id> <app> <W> <T> "<args or DEFAULT>" <out.gz>
# A debug build of the same CONFIGS gives the same cycle count as the normal build (checked: relu -n4096 4x4,
# 99913 cycles both ways); scripts/wl_timeline.py re-checks every trace against the E1 row when sizes match.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
source "$HERE/env_node04.sh"
id=$1 app=$2 w=$3 t=$4 args=$5 out=$6
VX=$(printf "%s/build_t%02d" "$VORTEX_HOME" "$id")
if [ ! -f "$VX/.ready" ]; then
  mkdir -p "$VX" && ( cd "$VX" && ../configure --xlen=32 --tooldir="$TOOLDIR" >/dev/null &&
    make -s -C sw/kernel >/dev/null && make -s -C sw/runtime/stub >/dev/null ) && touch "$VX/.ready"
fi
export POCL_CACHE_DIR="$VX/pocl_cache"; mkdir -p "$POCL_CACHE_DIR"
bapp=${app%%.*}; [[ $bapp == ocl_* ]] && bapp="opencl/${bapp#ocl_}"
fifo=$(mktemp -u "$VX/trace.XXXX.fifo"); mkfifo "$fifo"
( grep --line-buffered -E 'pipeline issue:|^PERF|^PASSED|^Passed!|^Failed!|^FAILED' < "$fifo" | gzip -1 > "$out" ) &
reader=$!
if [ "$args" = DEFAULT ]; then aa=(); else aa=(--args="$args"); fi
s=$(date +%s)
( cd "$VX" && CONFIGS="-DVX_CFG_PLATFORM_MEMORY_LATENCY=0 -DVX_CFG_ISSUE_WIDTH=1" timeout 14400 ./ci/blackbox.sh --driver=simx \
    --app="$bapp" --warps="$w" --threads="$t" --perf=1 --debug=3 --log="$fifo" "${aa[@]}" ) > "$out.build.log" 2>&1
rc=$?
wait $reader; rm -f "$fifo"
echo "$app W=$w T=$t args=$args rc=$rc wall=$(( $(date +%s) - s ))s" >> "$(dirname "$out")/traces.log"
