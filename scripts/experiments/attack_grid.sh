#!/bin/bash
# Full attack x defense grid, 10 runs each. Usage: attack_grid.sh <attack_data_dir> <prefix> <emb_tau>
# e.g. attack_grid.sh taco_official/data/kindle_tspear_r0.1_t1234_s0_c4.0 tspear 0.7
set -u
A=$1; PREFIX=$2; TAU=$3; LAMBDA=1; FEAT_TAU=0.05
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv-taco/bin/python"
export DGLBACKEND=pytorch
BASE="--Dataset kindle --method DYGRA --gnn GCN --reduction_rate 0.5 --buffer_size 200 --seed 0 --num_runs 10"
C=$ROOT/taco_official/data/kindle/
AD=$ROOT/$A/
OUT=$ROOT/results/attacks/$PREFIX; mkdir -p $OUT/logs $OUT/raw
run() {  # name data_dir eval_dir extra...
  local name=$1 d=$2 e=$3; shift 3
  local tag=_${PREFIX}_$name t0=$(date +%s)
  (cd "$ROOT/taco_official/src" && $PY -W ignore train.py $BASE --data_dir $d --eval_data_dir $e "$@" --tag $tag > $OUT/logs/$tag.log 2>&1)
  local rc=$?
  cp "$ROOT"/taco_official/results/kindle/DYGRA_GCN_kindle_reduction_0.5${tag}_raw.pkl "$OUT/raw/" 2>/dev/null
  echo "$(date '+%F %T') $name exit $rc $(( $(date +%s) - t0 ))s"
}
run main        $AD $C
run evalptb     $AD $AD
run emb         $AD $C --defense emb --def_tau $TAU
run smooth      $AD $C --defense smooth --def_lambda $LAMBDA
run embsmooth   $AD $C --defense emb+smooth --def_tau $TAU --def_lambda $LAMBDA
run feat        $AD $C --defense feat --def_tau $FEAT_TAU
echo "$(date '+%F %T') GRID COMPLETE $PREFIX"
