#!/usr/bin/env bash
# Shared settings for all experiment scripts.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BENCH="$ROOT/build/bench"
RES="$ROOT/results"
DATA="$ROOT/data"
mkdir -p "$RES"
# Pin to one core if possible (set CORE= to disable).
CORE="${CORE-1}"
if [[ -n "$CORE" ]] && command -v taskset >/dev/null; then PIN="taskset -c $CORE"; else PIN=""; fi
HEADER="algo,type,dist,n,seed,rep,ns_per_key,ns_per_sort,batch"
MAIN_ALGOS="std_sort,pdqsort,ips4o,quicksort,lsd_radix,msd_radix"
SYNTH_DISTS="uniform zipf sorted reverse nearly_sorted few_unique sqrt_dups narrow16"
TYPES="u32 u64 f64"
REPS="${REPS:-5}"
# tuned parameters (written by scripts/run_tune.sh)
MSD_CUTOFF=128; LSD_BITS=11   # values chosen by run_tune.sh on the training set (see paper, Appendix A)
[[ -f "$RES/tuned_params.sh" ]] && source "$RES/tuned_params.sh"
TUNE_ARGS="--msd-cutoff $MSD_CUTOFF --lsd-bits $LSD_BITS"
# SOSD datasets present on disk (type:file)
sosd_list() {
  for f in books_200M_uint32 fb_200M_uint64 osm_cellids_200M_uint64 wiki_ts_200M_uint64; do
    # full file if present, else the 2^25-key systematic subsample (subsample_sosd.py)
    if [[ -s "$DATA/$f" ]]; then p="$DATA/$f"; elif [[ -s "$DATA/sub/$f" ]]; then p="$DATA/sub/$f"; else continue; fi
    if [[ $f == *uint32 ]]; then echo "u32:$p"; else echo "u64:$p"; fi
  done
}
