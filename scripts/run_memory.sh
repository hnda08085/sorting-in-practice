#!/usr/bin/env bash
# Peak extra resident memory of each algorithm (fresh process per run).
source "$(dirname "$0")/common.sh"
OUT="$RES/memory.csv"; echo "algo,type,dist,n,extra_kb" > "$OUT"
for t in u32 u64; do for a in ${MAIN_ALGOS//,/ }; do
  "$BENCH" --mem --type $t --dist uniform --n 16777216 --algos $a $TUNE_ARGS >> "$OUT"
done; done
