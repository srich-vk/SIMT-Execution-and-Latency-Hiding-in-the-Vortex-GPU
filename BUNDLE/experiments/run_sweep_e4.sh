#!/usr/bin/env bash
# Sweep driver: uses Vortex's own ci/blackbox.sh + SimX + built-in perf counters.
# Usage: run_sweep.sh <plan-file> <results.csv>
# plan line: <exp> <warps> <threads> <latency> <issue_width|-> <apps comma list>
set -u
VX=/home/claude/work/vortex/build2
PLAN=$1; OUT=$2; LOGDIR=$(dirname "$OUT")/logs; mkdir -p "$LOGDIR"
[ -f "$OUT" ] || echo "exp,app,warps,threads,latency,issue_width,status,wall_s,cycles,instrs,ipc,idle_pct,occupancy,simt_util,stall_scrb_pct,stall_ibuf_pct,stall_opds_pct,stall_lsu_pct,load_lat,branches,divergent" > "$OUT"

args_for() { # constant total work per app
  local app=$1 w=$2 t=$3
  case $app in
    vecadd)  echo "-n16384" ;;
    sgemm)   echo "-n64" ;;
    sgemv)   echo "-m256 -n256" ;;
    diverge) echo "-n$(( 1024 / (w*t) )) -d4" ;;
    diverge_loop) echo "-n${DL_N:-1024}" ;;
    diverge_large) echo "-n${DLG_N:-64}" ;;
    bfs) echo "-n${BFS_N:-1024}" ;;
    sort) echo "-n${SORT_N:-16}" ;;
    raycast) echo "" ;;
  esac
}

while read -r exp w t lat iw apps; do
  [ -z "${exp:-}" ] && continue; case $exp in \#*) continue;; esac
  cfg="-DVX_CFG_PLATFORM_MEMORY_LATENCY=$lat"
  [ "$iw" != "-" ] && cfg="$cfg -DVX_CFG_ISSUE_WIDTH=$iw"
  for app in ${apps//,/ }; do
    tag="${exp}_${app}_w${w}_t${t}_l${lat}_iw${iw}"
    if grep -q "^$exp,$app,$w,$t,$lat,$iw," "$OUT"; then continue; fi
    log="$LOGDIR/$tag.log"; s=$(date +%s)
    ( cd $VX && CONFIGS="$cfg" timeout 1200 ./ci/blackbox.sh --driver=simx --app=$app \
        --warps=$w --threads=$t --perf=1 --args="$(args_for $app $w $t)" ) > "$log" 2>&1
    rc=$?; wall=$(( $(date +%s) - s ))
    if grep -q "^PASSED" "$log"; then st=PASS; elif [ $rc -eq 124 ]; then st=TIMEOUT; else st=FAIL; fi
    vals=$(grep "^PERF:" "$log" | awk '
      { gsub(/[(),%]/," "); sec=$2; if(sec ~ /:$/) sub(/:$/,"",sec); else sec="main"; for(i=1;i<=NF;i++) if($i ~ /=/){split($i,a,"="); v[sec":"a[1]]=a[2]} }
      END { printf "%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s",
        v["main:cycles"],v["main:instrs"],v["main:IPC"],v["scheduler:idle"],v["scheduler:occupancy"],
        v["scheduler:simt_util"],v["stalls:scrb"],v["stalls:ibuf"],v["stalls:opds"],v["stalls:lsu"],
        v["memory:load_lat"],v["branches:total"],v["branches:divergent"] }')
    echo "$exp,$app,$w,$t,$lat,$iw,$st,$wall,$vals" >> "$OUT"
  done
done < "$PLAN"
echo SWEEP_DONE >> "$(dirname "$OUT")/progress.txt"
