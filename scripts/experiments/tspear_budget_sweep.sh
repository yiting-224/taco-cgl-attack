#!/bin/bash
# T-SPEAR budget sweep: generate data + 1-run eval-on-clean for several rates. ~2.5 min/run.
set -e
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
export DGLBACKEND=pytorch
PY="$ROOT/.venv-taco/bin/python"
for rate in 0.2 0.3 0.5; do
  d=taco_official/data/kindle_tspear_r${rate}_t1234_s0_c4.0
  [ -d "$d" ] || $PY -W ignore attacks/tspear_cgl.py --rate $rate --tasks 1 2 3 4 --seed 0 --cap_mult 4 2>&1 | grep -v Warning
  cd taco_official/src
  $PY -W ignore train.py --Dataset kindle --method DYGRA --gnn GCN --reduction_rate 0.5 --buffer_size 200 \
     --num_runs 1 --seed 0 --data_dir ../data/kindle_tspear_r${rate}_t1234_s0_c4.0/ \
     --eval_data_dir ../data/kindle/ --tag _tspear_sweep_r${rate} > ../tspear_sweep_r${rate}.log 2>&1
  echo "rate $rate done"
  cd "$ROOT"
done
echo "SWEEP COMPLETE"
