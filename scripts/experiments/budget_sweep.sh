#!/bin/bash
# Budget sweep for TGA and LoReTTA, main config (train on poisoned, eval on clean), 10 runs each.
# Budgets 0.2 0.3 0.5 1.0 (0.1 already in results/attacks/{tdga,loretta}). Usage: budget_sweep.sh
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv-taco/bin/python"
export DGLBACKEND=pytorch
DATA="$ROOT/taco_official/data"
CLEAN="$DATA/kindle/"
OUT="$ROOT/results/attacks/budget_sweep"; mkdir -p "$OUT/raw" "$OUT/logs"
BASE="--Dataset kindle --method DYGRA --gnn GCN --reduction_rate 0.5 --buffer_size 200 --seed 0 --num_runs 10"

run() {  # name data_dir
  local name=$1 d=$2 tag=_sweep_$1 t0
  t0=$(date +%s)
  (cd "$ROOT/taco_official/src" && $PY -W ignore train.py $BASE --data_dir "$d/" --eval_data_dir "$CLEAN" --tag "$tag" > "$OUT/logs/$tag.log" 2>&1)
  local rc=$?
  cp "$ROOT/taco_official/results/kindle/DYGRA_GCN_kindle_reduction_0.5${tag}_raw.pkl" "$OUT/raw/" 2>/dev/null
  echo "$(date '+%F %T') $name exit $rc $(( $(date +%s)-t0 ))s"
}

for b in 0.2 0.3 0.5 1.0; do
  d="$DATA/kindle_tdga_r${b}_t1234_s0"
  [ -f "$d/perturbation_log.pkl" ] || (cd "$ROOT" && $PY attacks/tdga_cgl.py --rate "$b" --tasks 1 2 3 4 --seed 0 --gpu 1 > "$OUT/logs/gen_tdga_r${b}.log" 2>&1)
  run "tdga_r${b}" "$d"
done
for b in 0.2 0.3 0.5 1.0; do
  d="$DATA/kindle_loretta_r${b}_t1234_s0_pagerank"
  [ -f "$d/perturbation_log.pkl" ] || (cd "$ROOT" && $PY attacks/loretta_cgl.py --rate "$b" --tasks 1 2 3 4 --seed 0 --gpu 1 > "$OUT/logs/gen_loretta_r${b}.log" 2>&1)
  run "loretta_r${b}" "$d"
done
echo "$(date '+%F %T') SWEEP COMPLETE"
