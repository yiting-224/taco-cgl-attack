#!/bin/bash
# Paper-budget forgetting isolation: poison only the last task, eval on clean, 10 runs.
# Kindle (poison task 4) + ACM (poison task 9). Clean baselines are reused (not rerun):
#   Kindle = official run, ACM = acmfg_clean.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv-taco/bin/python"; export DGLBACKEND=pytorch
DATA="$ROOT/taco_official/data"
OUT="$ROOT/results/attacks/paper_forgetting"; mkdir -p "$OUT/raw" "$OUT/logs"
BASE="--method DYGRA --gnn GCN --reduction_rate 0.5 --buffer_size 200 --seed 0 --num_runs 10"

run() {  # dataset_arg clean_dir data_dir tag
  local ds=$1 clean=$2 d=$3 tag=$4 t0; t0=$(date +%s)
  (cd "$ROOT/taco_official/src" && $PY -W ignore train.py $BASE --Dataset "$ds" --data_dir "$d/" --eval_data_dir "$clean/" --tag "$tag" > "$OUT/logs/$tag.log" 2>&1)
  local rc=$?
  cp "$ROOT/taco_official/results/$ds/DYGRA_GCN_${ds}_reduction_0.5${tag}_raw.pkl" "$OUT/raw/" 2>/dev/null
  echo "$(date '+%F %T') $tag exit $rc $(( $(date +%s)-t0 ))s"
}

# Kindle (poison task 4), eval clean kindle
KC="$DATA/kindle"
run kindle "$KC" "$DATA/kindle_tspear_paper_r0.3_linkprob_t4_s0_c4.0" _kpaper_tspear
run kindle "$KC" "$DATA/kindle_loretta_paper_replace0.3_t4_s0_pagerank" _kpaper_loretta
run kindle "$KC" "$DATA/kindle_tdga_paper_old_per_target10_t4_s0"       _kpaper_tdga
run kindle "$KC" "$DATA/kindle_memfreeze_paper_nodes0.05_t4_s0_c10"     _kpaper_memfreeze
# ACM (poison task 9), eval clean ACM
AC="$DATA/ACM"
run ACM "$AC" "$DATA/ACM_tspear_paper_r0.3_linkprob_t9_s0_c4.0"  _apaper_tspear
run ACM "$AC" "$DATA/ACM_loretta_paper_replace0.3_t9_s0_pagerank" _apaper_loretta
run ACM "$AC" "$DATA/ACM_tdga_paper_old_per_target10_t9_s0"       _apaper_tdga
run ACM "$AC" "$DATA/ACM_memfreeze_paper_nodes0.05_t9_s0_c10"     _apaper_memfreeze
echo "$(date '+%F %T') PAPER FORGETTING COMPLETE"
