"""Porownanie CUDA: dane w folderze Windows (bind mount) vs /tmp w kontenerze.

    python python/plot_cuda_compare.py   # -> results/plots/cuda_docker_compare_*.png
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES, OUT = ROOT / "results", ROOT / "results" / "plots"
SRC = {"folder Windows (bind mount)": ("cuda_bench.csv", "#d6542a"),
       "/tmp w kontenerze": ("cuda_windows_inside_docker_bench.csv", "#1baf7a")}
STYLE = {"sync": "--", "double": "-"}


def load():
    d = {}
    for name, (f, _) in SRC.items():
        df = pd.read_csv(RES / f)
        df["total_GBps"] = df["bytes"] / df["total_s"] / 1e9
        d[name] = df
    return d


def line_plot(d, exp, xcol, ycol, ylabel, title, fname, logx=True):
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for name, df in d.items():
        for mode in ("sync", "double"):
            s = df[(df.experiment == exp) & (df["mode"] == mode)]
            g = s.groupby(xcol)[ycol].median()
            ax.plot(g.index, g.values, STYLE[mode], marker="o", color=SRC[name][1],
                    label=f"{name}, {mode}")
    if logx:
        ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.set_xlabel(xcol == "buffer" and "rozmiar bufora [B]" or "rozmiar pliku [B]")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(True, alpha=.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / fname, dpi=150)
    plt.close(fig)


def phases_plot(d, fname):
    phases = [("read_s", "odczyt"), ("h2d_s", "H2D"), ("kernel_s", "kernel"),
              ("d2h_s", "D2H"), ("write_s", "zapis")]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    w = 0.38
    for i, (name, df) in enumerate(d.items()):
        s = df[(df.experiment == "buffer") & (df["mode"] == "sync") & (df.buffer == 16 * 2**20)]
        vals = [s[c].median() * 1000 for c, _ in phases]
        xs = [j + (i - .5) * w for j in range(len(phases))]
        ax.bar(xs, vals, w, color=SRC[name][1], label=name)
    ax.set_xticks(range(len(phases)))
    ax.set_xticklabels([n for _, n in phases])
    ax.set_ylabel("czas fazy [ms]")
    ax.set_title("Czas faz (100 MB, bufor 16 MiB, sync)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / fname, dpi=150)
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = load()
    line_plot(d, "buffer", "buffer", "total_GBps", "przepustowość całego potoku [GB/s]",
              "CUDA: bufor, Docker (folder Windows) vs /tmp", "cuda_docker_compare_buffer.png")
    line_plot(d, "filesize", "bytes", "total_GBps", "przepustowość całego potoku [GB/s]",
              "CUDA: rozmiar pliku, Docker (folder Windows) vs /tmp",
              "cuda_docker_compare_filesize.png")
    phases_plot(d, "cuda_docker_compare_phases.png")


if __name__ == "__main__":
    main()
