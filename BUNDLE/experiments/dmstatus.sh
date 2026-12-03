#!/usr/bin/env bash
# Status of the level-2/3 batch on each node (reads node-local /scratch through an overlapping job step).
for n in node01 node02 node03 node05 node07; do
  j=$(squeue -u $USER -h -o "%i %j %N" | awk -v n=$n '$2=="vxdm" && $3==n{print $1}')
  [ -z "$j" ] && { echo "$n: no running job"; continue; }
  srun --overlap --jobid=$j -N1 -n1 bash -c '
    cd /scratch/sricharan.v/runs_dm/'$n' 2>/dev/null || { echo "'$n': no run dir"; exit; }
    tot=0; for f in '$n'_def.txt; do tot=$((tot + $(awk "{n+=split(\$6,a,\",\")} END{print n+0}" $f))); done
    rows=$(cat res_dm.csv 2>/dev/null | grep -vc "^exp"); pass=$(cat res_dm.csv 2>/dev/null | grep -c ",PASS,")
    bad=$(cat res_dm.csv 2>/dev/null | grep -v "^exp" | grep -vc ",PASS,")
    echo "'$n': $rows/$tot rows (PASS $pass, other $bad)  running=$(pgrep -c -f "blackbo[x].sh")"' 2>&1 | tail -1
done
