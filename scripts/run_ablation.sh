#!/usr/bin/env bash
# Ablation: one component changed at a time, n = 2^22, seed 42, u32 and u64.
source "$(dirname "$0")/common.sh"
OUT="$RES/ablation.csv"; echo "$HEADER" > "$OUT"
ALGOS="lsd_radix,lsd_noskip,lsd_perpasshist,lsd_b8,lsd_b11,lsd_b16,msd_radix,msd_noskip,msd_cut1,quicksort,quicksort_nomed3,quicksort_nocutoff,pdqsort,pdqsort_branchy"
for t in u32 u64; do
  for d in $SYNTH_DISTS; do
    echo "ablation $t $d" >&2
    $PIN "$BENCH" --type $t --dist $d --n 4194304 --seed 42 --reps "$REPS" --algos $ALGOS $TUNE_ARGS >> "$OUT"
  done
  for s in $(sosd_list); do
    [[ ${s%%:*} == $t ]] || continue
    $PIN "$BENCH" --type $t --dist "sosd:${s#*:}" --n 4194304 --seed 42 --reps "$REPS" --algos $ALGOS $TUNE_ARGS >> "$OUT"
  done
done
