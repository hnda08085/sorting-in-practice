#!/usr/bin/env bash
# Main experiment (held-out instances): n = 2^24, seed 42, all synthetic
# distributions x key types, plus SOSD samples; 5 timed repetitions.
source "$(dirname "$0")/common.sh"
N="${N:-16777216}"
OUT="$RES/main.csv"; echo "$HEADER" > "$OUT"
for t in $TYPES; do for d in $SYNTH_DISTS; do
  echo "main $t $d" >&2
  $PIN "$BENCH" --type $t --dist $d --n $N --seed 42 --reps "$REPS" --algos $MAIN_ALGOS $TUNE_ARGS >> "$OUT"
done; done
for s in $(sosd_list); do
  echo "main $s" >&2
  $PIN "$BENCH" --type ${s%%:*} --dist "sosd:${s#*:}" --n $N --seed 42 --reps "$REPS" --algos $MAIN_ALGOS $TUNE_ARGS >> "$OUT"
done
