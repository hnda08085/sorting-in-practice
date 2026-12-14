"""Pick tuned parameters from the TRAINING-set results (results/tune.csv).

Criterion: smallest geometric mean (over training instances) of the median
time per key. Prints shell assignments for results/tuned_params.sh.
"""
import sys

import numpy as np
import pandas as pd

df = pd.read_csv(sys.argv[1])
med = df.groupby(["algo", "type", "dist"])["ns_per_key"].median().reset_index()
gm = med.groupby("algo")["ns_per_key"].apply(lambda s: float(np.exp(np.log(s).mean())))

msd = gm[gm.index.str.startswith("msd_cut")]
lsd = gm[gm.index.str.startswith("lsd_b")]
best_msd = int(msd.idxmin().replace("msd_cut", ""))
best_lsd = int(lsd.idxmin().replace("lsd_b", ""))
for k, v in gm.sort_index().items():
    print(f"# {k}: geomean {v:.3f} ns/key")
print(f"MSD_CUTOFF={best_msd}")
print(f"LSD_BITS={best_lsd}")
