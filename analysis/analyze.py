"""Regenerate every table and figure of the paper from results/*.csv.

    python3 analysis/analyze.py

Outputs: paper/figures/*.pdf, paper/tables/*.tex, results/summary.json
"""
import json
import math
import os
from itertools import combinations

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
FIG = os.path.join(ROOT, "paper", "figures")
TAB = os.path.join(ROOT, "paper", "tables")
os.makedirs(FIG, exist_ok=True)
os.makedirs(TAB, exist_ok=True)

MAIN = ["std_sort", "pdqsort", "ips4o", "quicksort", "lsd_radix", "msd_radix"]
LABEL = {"std_sort": "std::sort", "pdqsort": "pdqsort", "ips4o": "IPS$^4$o",
         "quicksort": "Quicksort$^\\ast$", "lsd_radix": "LSD radix$^\\ast$",
         "msd_radix": "MSD radix$^\\ast$"}
PLAIN = {"std_sort": "std::sort", "pdqsort": "pdqsort", "ips4o": "IPS4o",
         "quicksort": "quicksort (ours)", "lsd_radix": "LSD radix (ours)",
         "msd_radix": "MSD radix (ours)", "pdqsort_branchy": "pdqsort (branchy)"}
COLOR = {"std_sort": "#4C72B0", "pdqsort": "#DD8452", "ips4o": "#55A868",
         "quicksort": "#8C8C8C", "lsd_radix": "#C44E52", "msd_radix": "#8172B3",
         "pdqsort_branchy": "#E8B58C"}
MARK = {"std_sort": "o", "pdqsort": "s", "ips4o": "^", "quicksort": "x",
        "lsd_radix": "D", "msd_radix": "v"}
DIST_ORDER = ["uniform", "zipf", "sorted", "reverse", "nearly_sorted", "few_unique",
              "sqrt_dups", "narrow16"]
DIST_LABEL = {"uniform": "uniform", "zipf": "zipf", "sorted": "sorted",
              "reverse": "reverse", "nearly_sorted": "nearly sorted",
              "few_unique": "16 distinct", "sqrt_dups": "$\\sqrt{n}$ distinct",
              "narrow16": "narrow ($<2^{16}$)",
              "sosd_books_200M_uint32": "SOSD books", "sosd_fb_200M_uint64": "SOSD fb",
              "sosd_osm_cellids_200M_uint64": "SOSD osm",
              "sosd_wiki_ts_200M_uint64": "SOSD wiki"}
PLAIN_DIST = {"uniform": "uniform", "zipf": "zipf", "sorted": "sorted", "reverse": "reverse",
              "nearly_sorted": "nearly sorted", "few_unique": "16 distinct", "sqrt_dups": "sqrt(n) distinct",
              "narrow16": "narrow (<2^16)", "sosd_books_200M_uint32": "SOSD books",
              "sosd_fb_200M_uint64": "SOSD fb", "sosd_osm_cellids_200M_uint64": "SOSD osm",
              "sosd_wiki_ts_200M_uint64": "SOSD wiki"}
TYPE_LABEL = {"u32": "u32", "u64": "u64", "f64": "f64"}
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "legend.fontsize": 7,
                     "figure.dpi": 150, "savefig.bbox": "tight", "pdf.fonttype": 42})
summary = {}


def load(name):
    p = os.path.join(RES, name)
    return pd.read_csv(p) if os.path.exists(p) and os.path.getsize(p) > 100 else None


def dist_key(d):
    return (DIST_ORDER.index(d) if d in DIST_ORDER else 100, d)


def med_table(df):
    g = df.groupby(["type", "dist", "n", "algo"])["ns_per_key"]
    out = g.median().rename("med").to_frame()
    out["q1"] = g.quantile(0.25)
    out["q3"] = g.quantile(0.75)
    out["min"] = g.min()
    out["max"] = g.max()
    return out.reset_index()


def holm(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (m - rank) * pvals[i])
        adj[i] = min(1.0, run)
    return adj


def fmt_p(p):
    if p < 1e-4:
        return "$<10^{-4}$"
    return f"{p:.4f}"


# --------------------------------------------------------------------- main
main = load("main.csv")
if main is not None:
    mt = med_table(main)
    inst = mt.pivot_table(index=["type", "dist"], columns="algo", values="med")
    inst = inst[[a for a in MAIN if a in inst.columns]]
    inst = inst.loc[sorted(inst.index, key=lambda t: (["u32", "u64", "f64"].index(t[0]), dist_key(t[1])))]
    n_main = int(main["n"].iloc[0])
    summary["main_n"] = n_main
    summary["main_instances"] = len(inst)

    # per-instance: is the winner significantly faster than the runner-up?
    # (two-sided Mann-Whitney U on the repetitions, alpha = 0.05)
    sig = {}
    for (t, d), row in inst.iterrows():
        r = row.sort_values()
        a1, a2 = r.index[0], r.index[1]
        x = main[(main.type == t) & (main.dist == d) & (main.algo == a1)]["ns_per_key"]
        y = main[(main.type == t) & (main.dist == d) & (main.algo == a2)]["ns_per_key"]
        p = stats.mannwhitneyu(x, y, alternative="two-sided").pvalue
        sig[(t, d)] = (a1, p < 0.05)

    # LaTeX main table
    lines = ["\\begin{tabular}{ll" + "r" * len(inst.columns) + "}", "\\toprule",
             "type & input & " + " & ".join(LABEL[a] for a in inst.columns) + " \\\\", "\\midrule"]
    prev_t = None
    for (t, d), row in inst.iterrows():
        if prev_t is not None and t != prev_t:
            lines.append("\\midrule")
        best = row.idxmin()
        cells = []
        for a in inst.columns:
            v = row[a]
            s = f"{v:.1f}" if v < 100 else f"{v:.0f}"
            if a == best:
                s = "\\textbf{" + s + "}" + ("$^\\dagger$" if sig[(t, d)][1] else "")
            cells.append(s)
        lines.append(f"{TYPE_LABEL[t] if t != prev_t else ''} & {DIST_LABEL.get(d, d)} & " + " & ".join(cells) + " \\\\")
        prev_t = t
    # geometric means
    gm = np.exp(np.log(inst).mean())
    lines.append("\\midrule")
    best_gm = gm.idxmin()
    lines.append("\\multicolumn{2}{l}{geometric mean} & " + " & ".join(
        ("\\textbf{%.1f}" % gm[a]) if a == best_gm else "%.1f" % gm[a] for a in inst.columns) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(TAB, "main_table.tex"), "w").write("\n".join(lines) + "\n")
    summary["geomean_ns_per_key"] = gm.round(3).to_dict()
    summary["wins"] = inst.idxmin(axis=1).value_counts().to_dict()
    summary["speedup_vs_std_sort_geomean"] = (gm["std_sort"] / gm).round(3).to_dict()
    # spread: worst relative IQR across all cells
    mt_main = mt.copy()
    mt_main["rel_iqr"] = (mt_main.q3 - mt_main.q1) / mt_main.med
    summary["median_rel_iqr"] = float(mt_main.rel_iqr.median())
    summary["max_rel_iqr"] = float(mt_main.rel_iqr.max())

    # pairwise Wilcoxon signed-rank tests across instances (Holm-corrected)
    pairs = [("lsd_radix", "std_sort"), ("lsd_radix", "pdqsort"), ("lsd_radix", "ips4o"),
             ("ips4o", "pdqsort"), ("ips4o", "std_sort"), ("pdqsort", "std_sort"),
             ("msd_radix", "ips4o"), ("msd_radix", "std_sort"), ("quicksort", "std_sort"),
             ("lsd_radix", "msd_radix")]
    rows = []
    for a, b in pairs:
        ratio = inst[b] / inst[a]  # >1 means a faster
        res = stats.wilcoxon(inst[a], inst[b], alternative="two-sided")
        rows.append(dict(a=a, b=b, gm_speedup=float(np.exp(np.log(ratio).mean())),
                         wins=int((ratio > 1).sum()), losses=int((ratio < 1).sum()), p=res.pvalue))
    padj = holm(np.array([r["p"] for r in rows]))
    for r, pa in zip(rows, padj):
        r["p_holm"] = float(pa)
    summary["wilcoxon"] = rows
    lines = ["\\begin{tabular}{lrrrl}", "\\toprule",
             "comparison ($A$ vs.\\ $B$) & speed-up of $A$ & $A$ wins & $B$ wins & $p$ (Holm) \\\\",
             "\\midrule"]
    for r in rows:
        star = "" if r["p_holm"] < 0.05 else " (n.s.)"
        lines.append(f"{LABEL[r['a']]} vs.\\ {LABEL[r['b']]} & {r['gm_speedup']:.2f}$\\times$ & {r['wins']} & {r['losses']} & {fmt_p(r['p_holm'])}{star} \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(TAB, "wilcoxon.tex"), "w").write("\n".join(lines) + "\n")

    # subgroup analysis: random-order vs. presorted inputs
    RANDOM = {"uniform", "zipf", "few_unique", "sqrt_dups", "narrow16"}
    is_rnd = np.array([d in RANDOM or d.startswith("sosd") for _, d in inst.index])
    lines = ["\\begin{tabular}{lrrrr}", "\\toprule",
             "& \\multicolumn{2}{c}{random order (%d inst.)} & \\multicolumn{2}{c}{presorted (%d inst.)} \\\\" % (is_rnd.sum(), (~is_rnd).sum()),
             "comparison ($A$ vs.\\ $B$) & speed-up of $A$ & $p$ & speed-up of $A$ & $p$ \\\\", "\\midrule"]
    sub_rows = []
    for a, b in [("lsd_radix", "std_sort"), ("lsd_radix", "ips4o"), ("lsd_radix", "pdqsort"), ("ips4o", "pdqsort"),
                 ("msd_radix", "std_sort"), ("quicksort", "std_sort")]:
        cells = []
        for mask in (is_rnd, ~is_rnd):
            x, y = inst[a][mask], inst[b][mask]
            g = float(np.exp(np.log(y / x).mean()))
            p = stats.wilcoxon(x, y).pvalue
            cells += [f"{g:.2f}$\\times$", fmt_p(p)]
            sub_rows.append(dict(a=a, b=b, group="random" if mask is is_rnd else "presorted", gm=g, p=float(p)))
        lines.append(f"{LABEL[a]} vs.\\ {LABEL[b]} & " + " & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(TAB, "subgroups.tex"), "w").write("\n".join(lines) + "\n")
    summary["subgroups"] = sub_rows

    # Figure: speed-up over std::sort heatmap
    sp = inst.rdiv(inst["std_sort"], axis=0)
    fig, ax = plt.subplots(figsize=(7.0, 0.095 * len(sp) + 0.9))
    data = np.log2(sp.values)
    im = ax.imshow(data, cmap="RdBu", vmin=-4, vmax=4, aspect="auto")
    ax.set_xticks(range(len(sp.columns)))
    ax.set_xticklabels([PLAIN[a] for a in sp.columns], rotation=20, ha="right")
    ax.set_yticks(range(len(sp)))
    ax.set_yticklabels([f"{t}  {PLAIN_DIST.get(d, d)}" for t, d in sp.index], fontsize=5.5)
    for i in range(sp.shape[0]):
        for j in range(sp.shape[1]):
            v = sp.values[i, j]
            ax.text(j, i, f"{v:.2f}" if v < 10 else f"{v:.0f}", ha="center", va="center", fontsize=5,
                    color="white" if abs(data[i, j]) > 2.2 else "black")
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.set_label("speed-up over std::sort (log$_2$ scale)")
    cb.set_ticks([-4, -2, 0, 2, 4])
    cb.set_ticklabels(["1/16", "1/4", "1", "4", "16"])
    ax.set_title(f"Speed-up over std::sort, $n = 2^{{{int(math.log2(n_main))}}}$ keys (median of {main.rep.nunique()} runs)")
    fig.savefig(os.path.join(FIG, "speedup_heatmap.pdf"))
    plt.close(fig)

    # Figure: performance profile (Dolan & More)
    r = inst.div(inst.min(axis=1), axis=0)
    taus = np.logspace(0, math.log10(max(20, r.values.max() * 1.05)), 400)
    fig, ax = plt.subplots(figsize=(3.3, 2.3))
    for a in inst.columns:
        ax.step(taus, [(r[a] <= t).mean() for t in taus], where="post", label=PLAIN[a], color=COLOR[a])
    ax.set_xscale("log")
    ax.set_xlabel("$\\tau$ (time / best time on the instance)")
    ax.set_ylabel("fraction of instances")
    ax.set_ylim(0, 1.02)
    ax.grid(alpha=0.3, which="both")
    ax.legend(loc="lower right", frameon=False)
    fig.savefig(os.path.join(FIG, "perf_profile.pdf"))
    plt.close(fig)
    summary["within_1.25_of_best"] = {a: float((r[a] <= 1.25).mean()) for a in inst.columns}
    inst.round(3).to_csv(os.path.join(RES, "main_medians.csv"))

# ------------------------------------------------------------------ scaling
sc = load("scaling.csv")
if sc is not None and main is not None:  # n = 2^24 points come from the main experiment
    sc = pd.concat([sc, main[main.n > sc.n.max()]], ignore_index=True)
if sc is not None:
    st = med_table(sc)
    fits = []
    panels = [("u64", "uniform"), ("u32", "uniform"), ("u64", "zipf"), ("u64", "few_unique")]
    fig, axes = plt.subplots(1, 4, figsize=(7.0, 2.4), sharey=False)
    for ax, (t, d) in zip(axes, panels):
        sub = st[(st.type == t) & (st.dist == d)]
        for a in MAIN:
            s = sub[sub.algo == a].sort_values("n")
            if s.empty:
                continue
            ax.errorbar(s.n, s.med, yerr=[s.med - s.q1, s.q3 - s.med], marker=MARK[a], ms=3,
                        lw=1, color=COLOR[a], label=PLAIN[a], capsize=0)
        ax.set_xscale("log", base=2)
        ax.set_yscale("log")
        ax.set_title(f"{t}, {PLAIN_DIST[d]}")
        ax.yaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter("%g"))
        ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_xlabel("n (keys)")
        ax.grid(alpha=0.3, which="both")
    axes[0].set_ylabel("time per key (ns)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=6, frameon=False, bbox_to_anchor=(0.5, -0.04))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(os.path.join(FIG, "scaling.pdf"))
    plt.close(fig)

    # total time log-log + fitted exponents (uniform u64, n >= 2^14)
    fig, ax = plt.subplots(figsize=(3.3, 2.4))
    sub = st[(st.type == "u64") & (st.dist == "uniform")]
    for a in MAIN:
        s = sub[sub.algo == a].sort_values("n")
        tot = s.med * s.n / 1e6  # ms
        ax.plot(s.n, tot, marker=MARK[a], ms=3, lw=1, color=COLOR[a], label=PLAIN[a])
        big = s[s.n >= 2 ** 14]
        slope, icpt, *_ = stats.linregress(np.log2(big.n), np.log2(big.med * big.n))
        # compare with n log n: regress time / (n log2 n)
        nl = big.med * big.n / (big.n * np.log2(big.n))
        fits.append(dict(algo=a, exponent=float(slope),
                         ns_per_key_small=float(s.med.iloc[0]), ns_per_key_large=float(s.med.iloc[-1]),
                         nlogn_const_small=float(nl.iloc[0]), nlogn_const_large=float(nl.iloc[-1])))
    ns = np.array(sorted(sub.n.unique()), dtype=float)
    ref = ns / ns[0] * sub[(sub.algo == "lsd_radix")].sort_values("n").med.iloc[0] * ns[0] / 1e6
    ax.plot(ns, ref, "k:", lw=0.8, label="$\\propto n$")
    ref2 = ns * np.log2(ns) / (ns[0] * np.log2(ns[0])) * sub[(sub.algo == "std_sort")].sort_values("n").med.iloc[0] * ns[0] / 1e6
    ax.plot(ns, ref2, "k--", lw=0.8, label="$\\propto n\\log n$")
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.set_xlabel("n (keys)")
    ax.set_ylabel("total sort time (ms)")
    ax.set_title("u64 uniform: log-log scaling")
    ax.grid(alpha=0.3, which="both")
    ax.legend(frameon=False, fontsize=5.5, ncol=2)
    fig.savefig(os.path.join(FIG, "loglog.pdf"))
    plt.close(fig)
    summary["scaling_fits_u64_uniform"] = fits
    lines = ["\\begin{tabular}{lrrrrr}", "\\toprule",
             "algorithm & fitted exponent & \\multicolumn{2}{c}{ns per key} & \\multicolumn{2}{c}{ns per $n\\log_2 n$} \\\\",
             "& ($n\\ge 2^{14}$) & $n=2^{10}$ & $n=2^{24}$ & $n=2^{14}$ & $n=2^{24}$ \\\\", "\\midrule"]
    for f in fits:
        lines.append(f"{LABEL[f['algo']]} & {f['exponent']:.3f} & {f['ns_per_key_small']:.1f} & {f['ns_per_key_large']:.1f} & {f['nlogn_const_small']:.2f} & {f['nlogn_const_large']:.2f} \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(TAB, "scaling_fit.tex"), "w").write("\n".join(lines) + "\n")
    st.to_csv(os.path.join(RES, "scaling_medians.csv"), index=False)

# ----------------------------------------------------------------- ablation
ab = load("ablation.csv")
if ab is not None:
    at = med_table(ab)
    piv = at.pivot_table(index=["type", "dist"], columns="algo", values="med")
    groups = [  # (baseline, variant, description)
        ("lsd_radix", "lsd_noskip", "LSD: no skipping of trivial passes"),
        ("lsd_radix", "lsd_perpasshist", "LSD: one histogram pass per digit"),
        ("lsd_radix", "lsd_b8", "LSD: 8-bit digits"),
        ("lsd_radix", "lsd_b16", "LSD: 16-bit digits"),
        ("msd_radix", "msd_noskip", "MSD: no skipping of trivial digits"),
        ("msd_radix", "msd_cut1", "MSD: no insertion-sort cut-off"),
        ("quicksort", "quicksort_nomed3", "Quicksort: middle element as pivot"),
        ("quicksort", "quicksort_nocutoff", "Quicksort: no insertion-sort cut-off"),
        ("pdqsort", "pdqsort_branchy", "pdqsort: branchy partitioning"),
    ]
    rows = []
    for base, var, desc in groups:
        if base not in piv or var not in piv:
            continue
        if base == "lsd_radix" and var == "lsd_b%d" % summary.get("lsd_bits", -1):
            continue
        ratio = piv[var] / piv[base]  # > 1: variant slower -> component helps
        p = stats.wilcoxon(piv[var], piv[base]).pvalue if (ratio != 1).any() else 1.0
        rows.append(dict(base=base, var=var, desc=desc, gm=float(np.exp(np.log(ratio).mean())),
                         lo=float(ratio.min()), hi=float(ratio.max()),
                         argmax=" ".join(ratio.idxmax()), argmin=" ".join(ratio.idxmin()), p=p,
                         per=ratio.round(3).to_dict()))
    padj = holm(np.array([r["p"] for r in rows]))
    for r, pa in zip(rows, padj):
        r["p_holm"] = float(pa)
    summary["ablation"] = [{k: v for k, v in r.items() if k != "per"} for r in rows]
    lines = ["\\begin{tabular}{lrrrl}", "\\toprule",
             "variant (one change w.r.t.\\ the full algorithm) & slowdown (geo.\\ mean) & min & max & $p$ (Holm) \\\\",
             "\\midrule"]
    for r in rows:
        lines.append(f"{r['desc']} & {r['gm']:.2f}$\\times$ & {r['lo']:.2f} & {r['hi']:.2f} & {fmt_p(r['p_holm'])} \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(TAB, "ablation.tex"), "w").write("\n".join(lines) + "\n")

    # figure: per-instance slowdown for selected ablations (u64)
    sel = [r for r in rows if r["var"] in ("lsd_noskip", "msd_cut1", "pdqsort_branchy", "quicksort_nocutoff", "lsd_perpasshist")]
    fig, ax = plt.subplots(figsize=(7.0, 2.2))
    dists = [d for d in sorted(piv.loc["u64"].index, key=dist_key)]
    w = 0.8 / max(1, len(sel))
    for k, r in enumerate(sel):
        vals = [r["per"].get(("u64", d), np.nan) for d in dists]
        ax.bar(np.arange(len(dists)) + k * w - 0.4 + w / 2, vals, w, label=r["desc"])
    ax.axhline(1, color="k", lw=0.6)
    ax.set_yscale("log", base=2)
    ax.set_xticks(range(len(dists)))
    ax.set_xticklabels([PLAIN_DIST.get(d, d) for d in dists], rotation=15)
    ax.set_ylabel("time(variant) / time(full)")
    ax.set_title("Ablation, u64, $n = 2^{22}$ (bars above 1: the removed component helps)", pad=22)
    ax.legend(frameon=False, fontsize=6, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    ax.grid(alpha=0.3, axis="y")
    fig.savefig(os.path.join(FIG, "ablation.pdf"))
    plt.close(fig)

# --------------------------------------------------------------- cachegrind
cg = load("cachegrind.csv")
if cg is not None:
    base = cg[cg.algo == "noop"].set_index(["type", "dist"])
    rows = []
    for _, r in cg[cg.algo != "noop"].iterrows():
        b = base.loc[(r.type, r.dist)]
        d = {k: (r[k] - b[k]) / r.n for k in ["Ir", "D1mr", "D1mw", "DLmr", "DLmw", "Bc", "Bcm"]}
        d.update(algo=r.algo, type=r.type, dist=r.dist, n=r.n)
        rows.append(d)
    cgd = pd.DataFrame(rows)
    cgd["D1m"] = cgd.D1mr + cgd.D1mw
    cgd["DLm"] = cgd.DLmr + cgd.DLmw
    cgd.round(4).to_csv(os.path.join(RES, "cachegrind_per_key.csv"), index=False)
    algos = MAIN + ["pdqsort_branchy"]
    sub = cgd[(cgd.type == "u64") & (cgd.dist == "uniform")].set_index("algo").reindex(algos)
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.0))
    for ax, (col, title) in zip(axes, [("Ir", "instructions / key"), ("Bcm", "branch mispredictions / key"),
                                       ("D1m", "L1-D misses / key")]):
        ax.bar(range(len(algos)), sub[col], color=[COLOR[a] for a in algos])
        ax.set_xticks(range(len(algos)))
        ax.set_xticklabels([PLAIN[a].replace(" (ours)", "*") for a in algos], rotation=40, ha="right", fontsize=6)
        ax.set_title(title)
        ax.grid(alpha=0.3, axis="y")
    fig.suptitle("Cachegrind (simulated), u64 uniform, $n = 2^{20}$", y=1.03)
    fig.savefig(os.path.join(FIG, "cachegrind.pdf"))
    plt.close(fig)
    lines = ["\\begin{tabular}{llrrrrr}", "\\toprule",
             "input & algorithm & instr. & branches & mispred. & L1-D miss & LL miss \\\\", "\\midrule"]
    for d in ["uniform", "zipf", "nearly_sorted", "few_unique", "narrow16"]:
        s = cgd[(cgd.type == "u64") & (cgd.dist == d)].set_index("algo").reindex(algos)
        first = True
        for a in algos:
            r = s.loc[a]
            lines.append(f"{DIST_LABEL[d] if first else ''} & {PLAIN[a]} & {r.Ir:.0f} & {r.Bc:.1f} & {r.Bcm:.2f} & {r.D1m:.2f} & {r.DLm:.3f} \\\\")
            first = False
        lines.append("\\midrule" if d != "narrow16" else "\\bottomrule")
    lines.append("\\end{tabular}")
    open(os.path.join(TAB, "cachegrind.tex"), "w").write("\n".join(lines) + "\n")
    summary["cachegrind_u64_uniform"] = sub[["Ir", "Bc", "Bcm", "D1m", "DLm"]].round(3).to_dict(orient="index")

    # correlation between simulated events and measured time (u64, n=2^20 from scaling)
    if sc is not None:
        st = med_table(sc)
        mm = st[(st.type == "u64") & (st.n == 1048576)][["dist", "algo", "med"]]
        j = cgd[cgd.type == "u64"].merge(mm, on=["dist", "algo"])
        if len(j) > 5:
            summary["spearman_time_vs_Bcm"] = float(stats.spearmanr(j.med, j.Bcm).statistic)
            summary["spearman_time_vs_Ir"] = float(stats.spearmanr(j.med, j.Ir).statistic)
            summary["spearman_time_vs_D1m"] = float(stats.spearmanr(j.med, j.D1m).statistic)

# ------------------------------------------------------------------ tuning
tu = load("tune.csv")
if tu is not None:
    tt = tu.groupby(["algo", "type", "dist"])["ns_per_key"].median().unstack(["type", "dist"])
    gm = np.exp(np.log(tt).mean(axis=1))
    order = [f"msd_cut{k}" for k in (16, 32, 64, 128, 256)] + [f"lsd_b{b}" for b in (8, 11, 16)]
    order = [o for o in order if o in tt.index]
    cols = list(tt.columns)
    lines = ["\\begin{tabular}{l" + "r" * (len(cols) + 1) + "}", "\\toprule",
             "variant & " + " & ".join(f"{t} {DIST_LABEL[d].replace('nearly sorted', 'n.-sorted')}" for t, d in cols) + " & geo.\\ mean \\\\",
             "\\midrule"]
    for fam in ("msd", "lsd"):
        fam_rows = [o for o in order if o.startswith(fam)]
        best = min(fam_rows, key=lambda o: gm[o])
        for o in fam_rows:
            nm = o.replace("msd_cut", "MSD cut-off ").replace("lsd_b", "LSD digit bits ")
            g = f"\\textbf{{{gm[o]:.1f}}}" if o == best else f"{gm[o]:.1f}"
            lines.append(nm + " & " + " & ".join(f"{tt.loc[o, c]:.1f}" for c in cols) + f" & {g} \\\\")
        if fam == "msd":
            lines.append("\\midrule")
    lines += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(TAB, "tuning.tex"), "w").write("\n".join(lines) + "\n")

# ------------------------------------------------------------------ memory
mem = load("memory.csv")
if mem is not None:
    summary["extra_memory_MB"] = {f"{r.algo}/{r.type}": round(r.extra_kb / 1024, 1) for r in mem.itertuples()}

json.dump(summary, open(os.path.join(RES, "summary.json"), "w"), indent=1, default=float)
print(json.dumps(summary, indent=1, default=float)[:6000])

# ------------------------------------------- aliasing + allocation (targeted)
al = load("aliasing.csv")
if al is not None:
    m = al.groupby(["dist", "n", "algo"])["ns_per_key"].median().unstack()
    lines = ["\\begin{tabular}{lrrrrr}", "\\toprule",
             "input & $n$ & LSD 8-bit & LSD 11-bit & LSD 16-bit & \\ipso \\\\", "\\midrule"]
    for d in ["sorted", "uniform"]:
        first = True
        for n in sorted(m.loc[d].index):
            r = m.loc[(d, n)]
            nn = "$2^{24}$" if n == 2 ** 24 else ("$2^{24}+%d$" % (n - 2 ** 24))
            lines.append(f"{d if first else ''} & {nn} & {r.lsd_b8:.1f} & {r.lsd_b11:.1f} & {r.lsd_b16:.1f} & {r.ips4o:.1f} \\\\")
            first = False
        if d == "sorted":
            lines.append("\\midrule")
    lines += ["\\bottomrule", "\\end{tabular}"]
    open(os.path.join(TAB, "aliasing.tex"), "w").write("\n".join(lines) + "\n")
    summary["aliasing"] = {f"{d}/{n}/{a}": float(v) for (d, n), row in m.iterrows() for a, v in row.items()}
alc = load("alloc.csv")
if alc is not None:
    m = alc.groupby(["type", "dist", "algo"])["ns_per_key"].median().unstack()
    summary["alloc_ns_per_key"] = {f"{t}/{d}": {"in_call": float(r.lsd_radix), "prealloc": float(r.lsd_prealloc)}
                                   for (t, d), r in m.iterrows()}
    json.dump(summary, open(os.path.join(RES, "summary.json"), "w"), indent=1, default=float)

# ------------------- benchmarking pitfall: repeatedly sorting the same input
old = load("scaling_repeated_input.csv")
if old is not None and sc is not None:
    o = old.groupby(["type", "dist", "n", "algo"])["ns_per_key"].median()
    nw = sc.groupby(["type", "dist", "n", "algo"])["ns_per_key"].median()
    rows = []
    for n in (1024, 4096, 16384, 65536):
        for a in MAIN:
            k = ("u64", "uniform", n, a)
            if k in o.index and k in nw.index:
                rows.append(dict(n=n, algo=a, same=float(o[k]), distinct=float(nw[k])))
    if rows:
        df = pd.DataFrame(rows)
        lines = ["\\begin{tabular}{l" + "rr" * 3 + "}", "\\toprule",
                 "& " + " & ".join(f"\\multicolumn{{2}}{{c}}{{$n=2^{{{int(math.log2(n))}}}$}}" for n in (1024, 4096, 65536)) + " \\\\",
                 "algorithm" + " & same & distinct" * 3 + " \\\\", "\\midrule"]
        for a in MAIN:
            cells = []
            for n in (1024, 4096, 65536):
                r = df[(df.algo == a) & (df.n == n)]
                cells += [f"{r.same.iloc[0]:.1f}", f"{r.distinct.iloc[0]:.1f}"] if len(r) else ["--", "--"]
            lines.append(LABEL[a] + " & " + " & ".join(cells) + " \\\\")
        lines += ["\\bottomrule", "\\end{tabular}"]
        open(os.path.join(TAB, "memorization.tex"), "w").write("\n".join(lines) + "\n")
        summary["memorization_u64_uniform"] = rows
        json.dump(summary, open(os.path.join(RES, "summary.json"), "w"), indent=1, default=float)
