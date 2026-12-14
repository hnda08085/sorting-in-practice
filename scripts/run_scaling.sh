#!/usr/bin/env bash
# Scaling: n = 2^10 ... 2^22 (every power of 4; the 2^24 points come from run_main.sh), u64 on all distributions,
# u32/f64 on uniform.
source "$(dirname "$0")/common.sh"
OUT="$RES/scaling.csv"; echo "$HEADER" > "$OUT"
SIZES="${SIZES:-1024 4096 16384 65536 262144 1048576 4194304}"  # n = 2^24 is taken from main.csv
run() { $PIN "$BENCH" --type $1 --dist "$2" --n $3 --seed 42 --reps "$REPS" --algos $MAIN_ALGOS $TUNE_ARGS >> "$OUT"; }
for n in $SIZES; do
  echo "scaling n=$n" >&2
  for d in $SYNTH_DISTS; do run u64 $d $n; done
  run u32 uniform $n; run f64 uniform $n
  for s in $(sosd_list); do run ${s%%:*} "sosd:${s#*:}" $n; done
done
