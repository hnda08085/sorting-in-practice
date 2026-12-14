#!/usr/bin/env bash
# Append SOSD rows to main/scaling/ablation results without re-running the
# synthetic instances (same settings as run_main/run_scaling/run_ablation).
#   bash scripts/run_sosd_only.sh wiki_ts_200M_uint64 [more names]
source "$(dirname "$0")/common.sh"
ABL="lsd_radix,lsd_noskip,lsd_perpasshist,lsd_b8,lsd_b11,lsd_b16,msd_radix,msd_noskip,msd_cut1,quicksort,quicksort_nomed3,quicksort_nocutoff,pdqsort,pdqsort_branchy"
for name in "$@"; do
  for s in $(sosd_list); do
    [[ $s == *"$name" ]] || continue
    t=${s%%:*}; f=${s#*:}
    echo "sosd main $name" >&2
    $PIN "$BENCH" --type $t --dist "sosd:$f" --n 16777216 --seed 42 --reps "$REPS" --algos $MAIN_ALGOS $TUNE_ARGS >> "$RES/main.csv"
    echo "sosd ablation $name" >&2
    $PIN "$BENCH" --type $t --dist "sosd:$f" --n 4194304 --seed 42 --reps "$REPS" --algos $ABL $TUNE_ARGS >> "$RES/ablation.csv"
    for n in 1024 4096 16384 65536 262144 1048576 4194304; do
      echo "sosd scaling $name $n" >&2
      $PIN "$BENCH" --type $t --dist "sosd:$f" --n $n --seed 42 --reps "$REPS" --algos $MAIN_ALGOS $TUNE_ARGS >> "$RES/scaling.csv"
    done
  done
done
