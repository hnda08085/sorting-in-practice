#!/usr/bin/env bash
# Tuning on the TRAINING set only: seed 1001, n = 2^22,
# {uniform, zipf, nearly_sorted} x {u32, u64}. Chooses the MSD insertion-sort
# cut-off and the LSD digit width; writes results/tuned_params.sh.
source "$(dirname "$0")/common.sh"
OUT="$RES/tune.csv"; echo "$HEADER" > "$OUT"
for t in u32 u64; do for d in uniform zipf nearly_sorted; do
  $PIN "$BENCH" --type $t --dist $d --n 4194304 --seed 1001 --reps "$REPS" \
    --algos msd_cut16,msd_cut32,msd_cut64,msd_cut128,msd_cut256,lsd_b8,lsd_b11,lsd_b16 >> "$OUT"
done; done
python3 "$ROOT/analysis/choose_tuning.py" "$OUT" > "$RES/tuned_params.sh"
cat "$RES/tuned_params.sh"
