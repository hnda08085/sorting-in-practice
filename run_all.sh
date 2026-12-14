#!/usr/bin/env bash
# One command to reproduce every table and figure of the paper.
#   ./run_all.sh            full run (~1-2 h on a laptop; more under valgrind)
#   QUICK=1 ./run_all.sh    smoke test with small inputs (~5 min)
set -euo pipefail
cd "$(dirname "$0")"
make all
./build/test_correctness
bash scripts/download_sosd.sh || echo "WARNING: SOSD download failed; continuing with synthetic inputs only"
if [[ "${QUICK:-0}" == 1 ]]; then
  export REPS=3 N=1048576 N_CG=65536 SIZES="1024 16384 262144"
fi
bash scripts/run_tune.sh
bash scripts/run_main.sh
bash scripts/run_scaling.sh
bash scripts/run_ablation.sh
bash scripts/run_memory.sh
bash scripts/run_cachegrind.sh
bash scripts/run_aliasing.sh
python3 analysis/analyze.py
echo "All results in results/, figures and tables in paper/figures and paper/tables."
