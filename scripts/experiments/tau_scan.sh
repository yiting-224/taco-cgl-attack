#!/bin/bash
# Stage 1: --defense emb threshold scan, 1 run, 50 epochs, on clean and random-control data.
cd "$(dirname "$0")/../../taco_official/src"
export DGLBACKEND=pytorch
PY=../../.venv-taco/bin/python
BASE="--Dataset kindle --method DYGRA --gnn GCN --reduction_rate 0.5 --buffer_size 200 --seed 0 --num_runs 1"
R=../data/kindle_random_r0.1_t1234_s0/
C=../data/kindle/
OUT=../../results/random_control/logs; mkdir -p $OUT
for tau in 0.6 0.7 0.8 0.9; do
  for d in clean random; do
    [ $d = clean ] && dir=$C || dir=$R
    tag=_tauscan_${d}_emb${tau}
    $PY -W ignore train.py $BASE --data_dir $dir --eval_data_dir $C --defense emb --def_tau $tau --tag $tag > $OUT/$tag.log 2>&1
    echo "$tag exit $?"
  done
done
