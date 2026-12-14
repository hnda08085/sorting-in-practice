#!/usr/bin/env bash
# Simulated hardware events with Cachegrind (instructions, D1/LL misses,
# conditional-branch mispredictions). Each run is corrected by subtracting a
# "noop" run that only generates and copies the input. Simulated caches:
# L1-D 48 KiB 12-way, last level 2 MiB 16-way (the L2 of our CPU), 64-byte lines.
source "$(dirname "$0")/common.sh"
N="${N_CG:-1048576}"
OUT="$RES/cachegrind.csv"
echo "algo,type,dist,n,Ir,D1mr,D1mw,DLmr,DLmw,Bc,Bcm" > "$OUT"
TMP=$(mktemp -d)
for t in u32 u64; do for d in uniform zipf nearly_sorted few_unique narrow16; do
  for a in noop ${MAIN_ALGOS//,/ } pdqsort_branchy; do
    valgrind --tool=cachegrind --cache-sim=yes --branch-sim=yes --I1=32768,8,64 --D1=49152,12,64 --LL=2097152,16,64 --cachegrind-out-file="$TMP/cg.out" \
      "$ROOT/build/bench_cg" --once --type $t --dist $d --n $N --seed 42 --algos $a $TUNE_ARGS 2>/dev/null
    vals=$(grep '^summary:' "$TMP/cg.out" | sed 's/summary: //')
    ev=$(grep '^events:' "$TMP/cg.out" | sed 's/events: //')
    python3 - "$ev" "$vals" "$a,$t,$d,$N" >> "$OUT" <<'PY'
import sys
ev=sys.argv[1].split(); v=dict(zip(ev,map(int,sys.argv[2].split())))
keys=["Ir","D1mr","D1mw","DLmr","DLmw","Bc","Bcm"]
print(sys.argv[3]+","+",".join(str(v.get(k,0)) for k in keys))
PY
  done
done; done
rm -rf "$TMP"
