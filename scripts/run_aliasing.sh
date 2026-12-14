#!/usr/bin/env bash
# Targeted experiment for the "sorted input is slow for LSD radix" case:
# with sorted keys 0..n-1 and n a power of two, all 2^B bucket write pointers
# are n/2^B elements apart (a multiple of 4 KiB), so they map to the same
# cache sets. Perturbing n by a small odd amount breaks the alignment.
source "$(dirname "$0")/common.sh"
OUT="$RES/aliasing.csv"; echo "$HEADER" > "$OUT"
for n in 16777216 16777259 16785407 17000000; do
  for d in sorted uniform; do
    $PIN "$BENCH" --type u32 --dist $d --n $n --seed 42 --reps "$REPS" --algos lsd_b8,lsd_b11,lsd_b16,ips4o >> "$OUT"
  done
done
# Cost of allocating (and page-faulting) the LSD scratch buffer inside the call.
OUT2="$RES/alloc.csv"; echo "$HEADER" > "$OUT2"
for t in u32 u64; do for d in uniform zipf; do
  $PIN "$BENCH" --type $t --dist $d --n 16777216 --seed 42 --reps 9 --algos lsd_radix,lsd_prealloc $TUNE_ARGS >> "$OUT2"
done; done
