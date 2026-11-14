#!/bin/bash
# ACM forgetting isolation: tasks 0-8 trained CLEAN, only task 9 poisoned, eval on clean, 10 runs.
# clean baseline + 4 attacks (tspear, loretta, tdga, memfreeze) each poisoning task 9 only.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv-taco/bin/python"
export DGLBACKEND=pytorch
DATA="$ROOT/taco_official/data"
CLEAN="$DATA/ACM/"
OUT="$ROOT/results/attacks/acm_forgetting"; mkdir -p "$OUT/raw" "$OUT/logs"
BASE="--Dataset ACM --method DYGRA --gnn GCN --reduction_rate 0.5 --buffer_size 200 --seed 0 --num_runs 10"

run() {  # name data_dir
  local name=$1 d=$2 tag=_acmfg_$1 t0
  t0=$(date +%s)
  (cd "$ROOT/taco_official/src" && $PY -W ignore train.py $BASE --data_dir "$d/" --eval_data_dir "$CLEAN" --tag "$tag" > "$OUT/logs/$tag.log" 2>&1)
  local rc=$?
  cp "$ROOT/taco_official/results/ACM/DYGRA_GCN_ACM_reduction_0.5${tag}_raw.pkl" "$OUT/raw/" 2>/dev/null
  echo "$(date '+%F %T') $name exit $rc $(( $(date +%s)-t0 ))s"
}

run clean      "$DATA/ACM"
run tspear_t9  "$DATA/ACM_tspear_r0.1_t9_s0_c4.0"
run loretta_t9 "$DATA/ACM_loretta_r0.1_t9_s0_pagerank"
run tdga_t9    "$DATA/ACM_tdga_r0.1_t9_s0"
run memfreeze_t9 "$DATA/ACM_memfreeze_r0.1_t9_s0_c30"
echo "$(date '+%F %T') ACM FORGETTING COMPLETE"
