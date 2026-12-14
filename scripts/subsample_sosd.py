"""Make a compact, distribution-preserving subsample of a SOSD key file.

    python3 subsample_sosd.py <sosd_file> <out_file> [m=33554432]

SOSD files hold a uint64 count followed by `count` sorted keys. We keep every
k-th key (systematic sample, k = count / m, offset k/2), which preserves the
empirical distribution up to quantization at 1/m, and write the result in the
same format. The benchmark then draws its seeded random samples from this
file. Used when the full 200M-key files cannot be moved to the measurement
machine; with the full files present, the benchmark uses them directly.
"""
import sys

import numpy as np

src, dst = sys.argv[1], sys.argv[2]
m = int(sys.argv[3]) if len(sys.argv) > 3 else 1 << 25
dtype = np.uint32 if src.endswith("uint32") else np.uint64
with open(src, "rb") as f:
    count = int(np.frombuffer(f.read(8), dtype=np.uint64)[0])
    keys = np.fromfile(f, dtype=dtype, count=count)
assert len(keys) == count, "short read"
step = count / m
idx = (np.arange(m) * step + step / 2).astype(np.int64)
sub = keys[idx]
assert np.all(sub[1:] >= sub[:-1]), "input not sorted"
with open(dst, "wb") as f:
    f.write(np.uint64(m).tobytes())
    sub.tofile(f)
print(f"{src}: {count} keys -> {dst}: {m} keys, min {sub[0]}, max {sub[-1]}, distinct {len(np.unique(sub))}")
