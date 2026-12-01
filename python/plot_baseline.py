"""Wykresy i tabela zbiorcza z results/baseline_*bench.csv (patrz bench_baseline.py).

    python python/plot_baseline.py results/baseline_Mac_bench.csv
        # -> results/plots/baseline_Mac_*.png, results/baseline_Mac_summary.csv

Punkty to mediany z powtorzen, wasy pokazuja min..max. Os Y jest logarytmiczna:
OpenSSL jest o rzad wielkosci (lub wiecej) szybszy od naszej implementacji.
"""
import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODES = {  # etykieta, kolor, znacznik
    "seq": ("nasza implementacja, sekwencyjnie", "#2a78d6", "o"),
    "openssl": ("OpenSSL (akceleracja sprzętowa)", "#eb6834", "s"),
}
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({
    "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "savefig.facecolor": "#fcfcfb",
    "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "text.color": INK, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "font.size": 10,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "legend.frameon": False, "lines.linewidth": 2, "lines.markersize": 6,
})


def load(path):
    """{(experiment, mode, x): {"kernel_s": [...], "total_s": [...], "bytes": n}}"""
    groups = defaultdict(lambda: defaultdict(list))
    xkey = {"buffer": "buffer", "filesize": "bytes"}
    with open(path, newline="") as fh:
        for r in csv.DictReader(fh):
            g = groups[(r["experiment"], r["mode"], int(r[xkey[r["experiment"]]]))]
            g["kernel_s"].append(float(r["kernel_s"]))
            g["total_s"].append(float(r["total_s"]))
            g["bytes"] = int(r["bytes"])
    return groups


def gbps(g, field):
    return [g["bytes"] / 1e9 / s for s in g[field] if s > 0]


def human(n):
    for unit, size in (("GiB", 1 << 30), ("MiB", 1 << 20), ("KiB", 1 << 10)):
        if n >= size:
            return f"{n / size:.3g} {unit}"
    return f"{n} B"


def plot_throughput(groups, experiment, xlabel, out):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    for ax, (field, title) in zip(axes, (("kernel_s", "jądro"), ("total_s", "cały potok"))):
        xs = []
        for mode, (label, colour, marker) in MODES.items():
            xs = sorted(x for (e, m, x) in groups if e == experiment and m == mode)
            vals = [gbps(groups[(experiment, mode, x)], field) for x in xs]
            if not any(vals):
                continue
            med = [statistics.median(v) for v in vals]
            err = [[m - min(v) for m, v in zip(med, vals)], [max(v) - m for m, v in zip(med, vals)]]
            ax.errorbar(xs, med, yerr=err, label=label, color=colour, marker=marker, capsize=3,
                        elinewidth=1, markeredgecolor="#fcfcfb", markeredgewidth=1)
        ax.set_xscale("log", base=2)
        ax.set_yscale("log")
        if xs:
            ax.set_xticks(xs)
            ax.set_xticklabels([human(x) for x in xs], rotation=30, ha="right")
        ax.minorticks_off()
        ax.set_title(f"Przepustowość - {title}")
        ax.set_xlabel(xlabel)
    axes[0].set_ylabel("GB/s (skala logarytmiczna)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=2)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(out, dpi=150)
    plt.close(fig)


def write_summary(groups, out):
    with open(out, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["experiment", "mode", "x", "runs", "kernel_s_median", "total_s_median",
                    "kernel_GBps_median", "total_GBps_median"])
        for (exp, mode, x), g in sorted(groups.items()):
            k, t = statistics.median(g["kernel_s"]), statistics.median(g["total_s"])
            w.writerow([exp, mode, x, len(g["kernel_s"]), f"{k:.6f}", f"{t:.6f}",
                        f"{g['bytes'] / 1e9 / k:.4f}" if k else "",
                        f"{g['bytes'] / 1e9 / t:.4f}" if t else ""])


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "baseline_bench.csv"
    prefix = src.stem.removesuffix("_bench")
    groups = load(src)
    plots = src.parent / "plots"
    plots.mkdir(exist_ok=True)
    plot_throughput(groups, "buffer", "rozmiar bufora", plots / f"{prefix}_buffer.png")
    plot_throughput(groups, "filesize", "rozmiar pliku", plots / f"{prefix}_filesize.png")
    summary = src.with_name(f"{prefix}_summary.csv")
    write_summary(groups, summary)
    print(f"wykresy: {plots}/{prefix}_*.png\ntabela:  {summary}")


if __name__ == "__main__":
    main()
