#!/bin/bash
# Forgetting experiments: tasks 0-3 trained CLEAN, only task 4 poisoned, eval on clean, 10 runs.
# B1: each attack poisons task 4 only. B2: forgetting-oriented TGA (gradient aimed at old nodes).
# If tasks 0-3 (learned cleanly) lose final-task performance => genuine forgetting (AF), no LA confound.
# Usage: forgetting_experiment.sh
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv-taco/bin/python"
export DGLBACKEND=pytorch
DATA="$ROOT/taco_official/data"
CLEAN="$DATA/kindle/"
OUT="$ROOT/results/attacks/forgetting"; mkdir -p "$OUT/raw" "$OUT/logs"
BASE="--Dataset kindle --method DYGRA --gnn GCN --reduction_rate 0.5 --buffer_size 200 --seed 0 --num_runs 10"

run() {  # name data_dir
  local name=$1 d=$2 tag=_forget_$1 t0
  t0=$(date +%s)
  (cd "$ROOT/taco_official/src" && $PY -W ignore train.py $BASE --data_dir "$d/" --eval_data_dir "$CLEAN" --tag "$tag" > "$OUT/logs/$tag.log" 2>&1)
  local rc=$?
  cp "$ROOT/taco_official/results/kindle/DYGRA_GCN_kindle_reduction_0.5${tag}_raw.pkl" "$OUT/raw/" 2>/dev/null
  echo "$(date '+%F %T') $name exit $rc $(( $(date +%s)-t0 ))s"
}

run tspear_t4    "$DATA/kindle_tspear_r0.1_t4_s0_c4.0"
run loretta_t4   "$DATA/kindle_loretta_r0.1_t4_s0_pagerank"
run tdga_t4      "$DATA/kindle_tdga_r0.1_t4_s0"
run memfreeze_t4 "$DATA/kindle_memfreeze_r0.1_t4_s0_c30"
run tdga_t4_forget "$DATA/kindle_tdga_r0.1_t4_s0_forget"
echo "$(date '+%F %T') FORGETTING COMPLETE"
