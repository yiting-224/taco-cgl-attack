#!/bin/bash
# Stage 2: random-control x defense grid, 10 runs each (docs/attack_design.md 4.1 / 5.4).
# Usage: random_control_grid.sh <emb_tau>
# Evaluation always on the clean graphs (--eval_data_dir clean), except random_none_evalptb.
# Clean / no-defense baseline = results/taco_reproduction/..._official_raw.pkl (not rerun).
set -u
TAU=$1; LAMBDA=1; FEAT_TAU=0.05
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT/taco_official/src"
export DGLBACKEND=pytorch
PY=../../.venv-taco/bin/python
BASE="--Dataset kindle --method DYGRA --gnn GCN --reduction_rate 0.5 --buffer_size 200 --seed 0 --num_runs 10"
R=../data/kindle_random_r0.1_t1234_s0/
C=../data/kindle/
OUT=$ROOT/results/random_control; mkdir -p $OUT/logs $OUT/raw
run() {  # name data_dir eval_dir extra...
  local name=$1 d=$2 e=$3; shift 3
  local tag=_rc_$name
  local t0=$(date +%s)
  $PY -W ignore train.py $BASE --data_dir $d --eval_data_dir $e "$@" --tag $tag > $OUT/logs/$tag.log 2>&1
  local rc=$?
  cp ../results/kindle/DYGRA_GCN_kindle_reduction_0.5${tag}_raw.pkl ../results/kindle/DYGRA_GCN_kindle_reduction_0.5${tag}.csv $OUT/raw/ 2>/dev/null
  echo "$(date '+%F %T') $name exit $rc $(( $(date +%s) - t0 ))s"
}
run random_none          $R $C
run random_none_evalptb  $R $R
run random_emb           $R $C --defense emb --def_tau $TAU
run clean_emb            $C $C --defense emb --def_tau $TAU
run random_smooth        $R $C --defense smooth --def_lambda $LAMBDA
run clean_smooth         $C $C --defense smooth --def_lambda $LAMBDA
run random_embsmooth     $R $C --defense emb+smooth --def_tau $TAU --def_lambda $LAMBDA
run clean_embsmooth      $C $C --defense emb+smooth --def_tau $TAU --def_lambda $LAMBDA
run random_feat          $R $C --defense feat --def_tau $FEAT_TAU
run clean_feat           $C $C --defense feat --def_tau $FEAT_TAU
echo "$(date '+%F %T') all done"
