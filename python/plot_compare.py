"""Porownanie czasu wszystkich wersji dla pliku 100 MB na obu maszynach.

    python python/plot_compare.py   # -> results/plots/compare_times.png

Dla kazdej wersji brana jest konfiguracja (tryb, liczba watkow lub procesow)
z najkrotsza mediana, osobno dla jadra i calego potoku, tak jak w tabeli
porownawczej w sprawozdaniu. Bufor 1 MiB, dla CUDA 16 MiB.
"""
import csv
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES, OUT = ROOT / "results", ROOT / "results" / "plots"
FILE = "file_100MB.bin"
MIB = 1 << 20

# maszyna -> [(etykieta, plik, tryby albo None dla wszystkich, bufor)]
SERIES = {
    "Mac": [
        ("sekwencyjna", "baseline_Mac_bench.csv", {"seq"}, MIB),
        ("OpenMP", "openmp_bench_Mac.csv", None, MIB),
        ("MPI", "mpi_Mac_bench.csv", None, MIB),
        ("OpenSSL", "baseline_Mac_bench.csv", {"openssl"}, MIB),
    ],
    "Windows/WSL2": [
        ("sekwencyjna", "baseline_windows_inside_docker_bench.csv", {"seq"}, MIB),
        ("OpenMP", "openmp_bench_Windows.csv", None, MIB),
        ("MPI", "mpi_bench.csv", None, MIB),
        ("OpenSSL", "baseline_windows_inside_docker_bench.csv", {"openssl"}, MIB),
        ("CUDA, folder Windows", "cuda_bench.csv", None, 16 * MIB),
        ("CUDA, /tmp", "cuda_windows_inside_docker_bench.csv", None, 16 * MIB),
    ],
}
COLOURS = {"kernel_s": ("samo szyfrowanie", "#2a78d6"), "total_s": ("cały potok (z I/O)", "#eb6834")}
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({
    "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb", "savefig.facecolor": "#fcfcfb",
    "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "text.color": INK, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "font.size": 10,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "legend.frameon": False,
})


def best_ms(fname, modes, buffer, field):
    """Najkrotsza mediana [ms] po konfiguracjach (tryb, watki/procesy)."""
    groups = defaultdict(list)
    with open(RES / fname, newline="") as fh:
        for r in csv.DictReader(fh):
            if r["file"] != FILE or int(r["buffer"]) != buffer:
                continue
            if modes and r["mode"] not in modes:
                continue
            key = (r["mode"], r.get("threads") or r.get("procs"))
            groups[key].append(float(r[field]))
    return min(statistics.median(v) for v in groups.values()) * 1000


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharex=True,
                             gridspec_kw={"width_ratios": [1, 1]})
    h = 0.38
    for ax, (machine, series) in zip(axes, SERIES.items()):
        labels = [s[0] for s in series]
        for i, field in enumerate(("kernel_s", "total_s")):
            vals = [best_ms(f, m, b, field) for _, f, m, b in series]
            ys = [j + (i - .5) * h for j in range(len(series))]
            name, colour = COLOURS[field]
            ax.barh(ys, vals, h * 0.92, color=colour, label=name)
            for y, v in zip(ys, vals):
                ax.text(v * 1.08, y, f"{v:.0f}" if v >= 10 else f"{v:.1f}".replace(".", ","),
                        va="center", fontsize=8, color=MUTED)
        ax.set_yticks(range(len(series)))
        ax.set_yticklabels(labels)
        ax.invert_yaxis()
        ax.set_xscale("log")
        ax.set_xlim(1, 5000)
        ax.set_xticks([1, 10, 100, 1000])
        ax.set_xticklabels(["1", "10", "100", "1000"])
        ax.set_xlabel("czas [ms], skala logarytmiczna")
        ax.set_title(machine)
        ax.grid(axis="y", visible=False)
    axes[0].legend(loc="lower right", fontsize=9)
    fig.suptitle("Czas przetwarzania pliku 100 MB, im krócej, tym lepiej",
                 x=0.01, ha="left", fontsize=12, fontweight="bold")
    fig.tight_layout()
    out = OUT / "compare_times.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print(out)


if __name__ == "__main__":
    main()
