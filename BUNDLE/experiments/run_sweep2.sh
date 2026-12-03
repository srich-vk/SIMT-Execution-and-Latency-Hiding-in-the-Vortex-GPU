#!/usr/bin/env bash
# Parallel sweep driver (extends run_sweep.sh: same plan-line format, same CSV columns, same PERF parser).
# Usage: run_sweep2.sh <plan-file> <results.csv> <num-workers>
#
# plan line:  <exp> <warps> <threads> <latency> <issue_width|-> <app1,app2,...> [opt=val;opt=val...]
#   optional 7th field (Phase 3 variants; the exp label must name the variant, since CSV columns are fixed):
#     cfg=-DVX_CFG_X=1,-DVX_CFG_Y=2   extra CONFIGS (comma separated)
#     cores=N  clusters=N  l2=1  perf=N (default 1)  args.<app>=...  (override apps.tsv args)
#
# apps.tsv: app<TAB>args<TAB>class<TAB>notes. args may use {W} {T} {WT} and {PER:N} (= N/(W*T), for apps
#   whose size is per hardware thread); DEFAULT = do not pass --args (the app Makefile's OPTS apply).
#   Apps named ocl_<x> run as --app=opencl/<x>; "<app>.<variant>" names a second argument set of <app>.
#
# Workers: one Vortex build dir per worker ($VORTEX_HOME/build_wNN), never shared, because apps sharing a
# build dir can rebuild SimX under each other. Workers claim plan lines from a counter under flock and append
# CSV rows under flock. A config already present in the CSV (key = exp,app,warps,threads,latency,issue_width)
# is skipped, so the driver resumes and two plans can share one CSV.
# Every run also writes all PERF key=values to <results>.perf.jsonl (inst_mix, dcache, memory classes...).
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
source "$HERE/env_node04.sh"
PLAN=$(readlink -f "$1"); OUT=$(readlink -f "$2"); NW=${3:-1}
APPS=${APPS_TSV:-$HERE/apps.tsv}
LOGDIR=$(dirname "$OUT")/logs; mkdir -p "$LOGDIR"
HDR="exp,app,warps,threads,latency,issue_width,status,wall_s,cycles,instrs,ipc,idle_pct,occupancy,simt_util,stall_scrb_pct,stall_ibuf_pct,stall_opds_pct,stall_lsu_pct,load_lat,branches,divergent"
[ -f "$OUT" ] || echo "$HDR" > "$OUT"
LOCK="$OUT.lock"; CTR="$PLAN.next.$(basename "$OUT")"
NL=$(grep -c '' "$PLAN")

ensure_build() { # $1 = build dir
  local b=$1
  [ -f "$b/.ready" ] && return 0
  mkdir -p "$b" && ( cd "$b" && ../configure --xlen=32 --tooldir="$TOOLDIR" >/dev/null &&
    make -s -C sw/kernel >/dev/null && make -s -C sw/runtime/stub >/dev/null ) && touch "$b/.ready"
}

app_args() { # app W T [override]
  local app=$1 w=$2 t=$3 a
  a=$(awk -F'\t' -v a="$app" '$1==a {print $2; exit}' "$APPS")
  [ -n "${4:-}" ] && a=$4
  local t16=$(( t < 16 ? t : 16 ))
  a=${a//\{WT\}/$((w*t))}; a=${a//\{W\}/$w}; a=${a//\{T16\}/$t16}; a=${a//\{T\}/$t}
  while [[ $a =~ \{PER:([0-9]+)\} ]]; do a=${a/"${BASH_REMATCH[0]}"/$(( BASH_REMATCH[1] / (w*t) ))}; done
  echo "$a"
}

run_line() { # worker_dir plan_line
  local VX=$1; shift
  local exp w t lat iw apps opts; read -r exp w t lat iw apps opts <<< "$*"
  local cfg="-DVX_CFG_PLATFORM_MEMORY_LATENCY=$lat" bb="" perf=1 o k v; unset VORTEX_DRAM_MODEL
  [ "$iw" != "-" ] && cfg="$cfg -DVX_CFG_ISSUE_WIDTH=$iw"
  declare -A ov=()
  IFS=';' read -ra OPTS <<< "${opts:-}"
  for o in "${OPTS[@]}"; do
    k=${o%%=*}; v=${o#*=}
    case $k in
      cfg) cfg="$cfg ${v//,/ }" ;;
      cores) bb="$bb --cores=$v" ;;
      clusters) bb="$bb --clusters=$v" ;;
      l2) [ "$v" = 1 ] && bb="$bb --l2cache" ;;
      perf) perf=$v ;;
      env) export "${v%%:*}=${v#*:}" ;;   # env=NAME:VALUE (e.g. VORTEX_DRAM_MODEL:bank)
      args.*) ov[${k#args.}]=$v ;;
    esac
  done
  for app in ${apps//,/ }; do
    if grep -q "^$exp,$app,$w,$t,$lat,$iw," "$OUT"; then continue; fi
    local bapp=${app%%.*}; [[ $bapp == ocl_* ]] && bapp="opencl/${bapp#ocl_}"   # "chase.cold" = variant of chase
    local args; args=$(app_args "$app" "$w" "$t" "${ov[$app]:-}")
    local tag="${exp}_${app}_w${w}_t${t}_l${lat}_iw${iw}" log s rc wall st vals
    log="$LOGDIR/$tag.log"; s=$(date +%s)
    ( cd "$VX" && echo "DRIVER: exp=$exp app=$app W=$w T=$t lat=$lat iw=$iw opts=${opts:-} args=$args build=$VX" &&
      if [ "$args" = DEFAULT ]; then aa=(); else aa=(--args="$args"); fi   # DEFAULT = the app Makefile's own OPTS
      CONFIGS="$cfg" timeout 1800 ./ci/blackbox.sh --driver=simx --app="$bapp" \
        --warps="$w" --threads="$t" --perf="$perf" $bb "${aa[@]}" ) > "$log" 2>&1
    rc=$?; wall=$(( $(date +%s) - s ))
    # success string: "PASSED!" for all apps except opencl/bfs, whose self-check prints "Passed!" / "Failed!"
    if grep -qE "^(PASSED|Passed!)" "$log"; then st=PASS; elif [ $rc -eq 124 ]; then st=TIMEOUT; else st=FAIL; fi
    # guards (a row counts only if all hold; otherwise the status says why):
    #  CFGERR    SimX's config stamp lacks an intended flag (CONFIGS dropped or mis-passed)
    #  NOPERF    PASSED but printed no PERF counters
    #  MULTIPERF more than one PERF block (parsers keep the last value per key; not trusted until checked)
    if [ $st = PASS ]; then
      local stamp="$VX/sw/runtime/simx_config.stamp" f
      for f in $cfg -DVX_CFG_NUM_WARPS=$w -DVX_CFG_NUM_THREADS=$t; do
        tr ' ' '\n' < "$stamp" 2>/dev/null | grep -qxF -- "$f" || { st=CFGERR; echo "DRIVER: missing $f in $stamp" >> "$log"; }
      done
      cp "$stamp" "$log.stamp" 2>/dev/null
    fi
    # gen_config.py crashing (e.g. python3 < 3.7 on PATH) makes common.mk silently replace CONFIGS
    if grep -q -E 'gen_config.py|SyntaxError' "$log" && grep -q 'SyntaxError' "$log"; then st=CFGERR; echo "DRIVER: gen_config.py failed" >> "$log"; fi
    local nperf; nperf=$(grep -c '^PERF: instrs=' "$log")
    if [ $st = PASS ] && [ "$nperf" -eq 0 ]; then st=NOPERF; fi
    if [ $st = PASS ] && [ "$nperf" -gt 1 ] && [ "${ALLOW_MULTIPERF:-0}" != 1 ]; then st=MULTIPERF; fi
    vals=$(grep "^PERF:" "$log" | awk '
      { gsub(/[(),%]/," "); sec=$2; if(sec ~ /:$/) sub(/:$/,"",sec); else sec="main"; for(i=1;i<=NF;i++) if($i ~ /=/){split($i,a,"="); v[sec":"a[1]]=a[2]} }
      END { printf "%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s",
        v["main:cycles"],v["main:instrs"],v["main:IPC"],v["scheduler:idle"],v["scheduler:occupancy"],
        v["scheduler:simt_util"],v["stalls:scrb"],v["stalls:ibuf"],v["stalls:opds"],v["stalls:lsu"],
        v["memory:load_lat"],v["branches:total"],v["branches:divergent"] }')
    local js; js=$(python3 - "$log" "$tag" "$exp" "$app" "$w" "$t" "$lat" "$iw" "$perf" "${opts:-}" "$args" "$st" <<'PY'
import json, re, sys
log, tag, exp, app, w, t, lat, iw, perf, opts, args, st = sys.argv[1:]
d = {"tag": tag, "exp": exp, "app": app, "warps": int(w), "threads": int(t), "latency": int(lat), "issue_width": iw,
     "perf_class": int(perf), "opts": opts, "args": args, "status": st, "perf": {}}
for line in open(log, errors="replace"):
    if not line.startswith("PERF:"): continue
    body = line[5:].strip()
    m = re.match(r"([A-Za-z0-9_ \-]+?):\s+(.*)", body)
    sec, rest = (m.group(1).strip(), m.group(2)) if m and "=" not in m.group(1) else ("main", body)
    for k, v in re.findall(r"([A-Za-z0-9_]+)=([^,\s]+)", rest):
        d["perf"].setdefault(sec, {})[k] = v
print(json.dumps(d))
PY
)
    ( flock 9; echo "$exp,$app,$w,$t,$lat,$iw,$st,$wall,$vals" >> "$OUT"; echo "$js" >> "$OUT.perf.jsonl" ) 9>"$LOCK"
  done
}

worker() { # id
  local id=$1 VX; VX=$(printf "%s/%s%02d" "$VORTEX_HOME" "${BUILD_PREFIX:-build_w}" "$id")   # BUILD_PREFIX lets two drivers run at once
  ensure_build "$VX" || { echo "worker $id: build dir setup failed" >&2; return 1; }
  export POCL_CACHE_DIR="$VX/pocl_cache"; mkdir -p "$POCL_CACHE_DIR"   # per-worker OpenCL kernel cache (default ~/.cache/pocl is shared NFS)
  while :; do
    local n; n=$( ( flock 9; c=$(cat "$CTR" 2>/dev/null || echo 0); echo $((c+1)) > "$CTR"; echo $((c+1)) ) 9>"$LOCK.q" )
    [ "$n" -gt "$NL" ] && break
    local line; line=$(sed -n "${n}p" "$PLAN")
    [ -z "${line// }" ] && continue; [[ $line == \#* ]] && continue
    run_line "$VX" "$line"
  done
}

[ "${JOIN_QUEUE:-0}" = 1 ] || rm -f "$CTR"   # JOIN_QUEUE=1: add workers to a running sweep of the same plan
for i in $(seq 1 "$NW"); do worker "$i" & sleep "${START_GAP:-2}"; done
wait
echo "SWEEP_DONE $(date) $PLAN" >> "$(dirname "$OUT")/progress.txt"
