#!/usr/bin/env bash
# Forgetting isolation (poison only the LAST task, eval clean) on general CGL baselines (finetune, er),
# using the same paper-budget poisoned data as the TACO run (results/attacks/paper_forgetting/).
# (A white-box phase, regenerating data with the target method as surrogate, was planned but not run:
#  the attack scripts were not modified. Run-0 checkpoints after task N-2 are saved in $OUT/ckpt for it.)
# Usage: bash scripts/experiments/cgl_baselines_forgetting.sh kindle|ACM [methods]
#   methods default "finetune er"; also ewc twp ssm, and twp100 = TWP with lambda_l = lambda_t = 100
#   (CGLB default 10000 barely learns new tasks on Kindle, so a weaker variant is run alongside).
set -u
cd "$(dirname "$0")/../.."
DS=${1:-kindle}
METHODS=${2:-finetune er}
PY=.venv-taco/bin/python; D=taco_official/data; OUT=results/attacks/cgl_baselines
mkdir -p $OUT/raw $OUT/logs $OUT/ckpt
export DGLBACKEND=pytorch
if [ "$DS" = kindle ]; then
  CLEAN=kindle; LAST=3; P=kindle; T=t4
  TSPEAR=${P}_tspear_paper_r0.3_linkprob_${T}_s0_c4.0
else
  CLEAN=ACM; LAST=8; P=ACM; T=t9
  TSPEAR=${P}_tspear_paper_r0.3_linkprob_${T}_s0_c4.0
fi
declare -A XF=([tspear]=$TSPEAR [loretta]=${P}_loretta_paper_replace0.3_${T}_s0_pagerank \
               [tdga]=${P}_tdga_paper_old_per_target10_${T}_s0 [memfreeze]=${P}_memfreeze_paper_nodes0.05_${T}_s0_c10)
run() {  # method data_dir tag [extra args]
  local m=$1 dd=$2 tag=$3; shift 3
  local s=$(date +%s)
  if [ "$m" = twp100 ]; then m=twp; tag=_l100$tag; set -- "$@" --twp_lambda_l 100 --twp_lambda_t 100; fi
  $PY -W ignore cgl_baselines/train_baseline.py --method $m --Dataset $DS --data_dir $dd --eval_data_dir $D/$CLEAN/ \
      --num_runs 10 --seed 0 --tag $tag "$@" > $OUT/logs/${m}_${DS}${tag}.log 2>&1
  echo "$(date '+%F %T') ${m} ${DS}${tag} exit $? $(( $(date +%s)-s ))s"
  cp taco_official/results/$DS/${m}_GCN_${DS}${tag}_raw.pkl $OUT/raw/ 2>/dev/null
}
for m in $METHODS; do
  if [ "$m" = finetune ] || [ "$m" = er ]; then
    run $m $D/$CLEAN/ _clean --save_ckpt $LAST --ckpt_path $OUT/ckpt/${m}_${DS}_after_t${LAST}.pt
  else
    run $m $D/$CLEAN/ _clean
  fi
  for a in tspear loretta tdga memfreeze; do run $m $D/${XF[$a]}/ _xfer_$a; done
done
echo "CGL BASELINES $DS COMPLETE"
