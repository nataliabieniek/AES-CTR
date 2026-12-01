"""Pomiary wersji sekwencyjnej i OpenSSL: rozgrzewka + powtorzenia, surowe wyniki do CSV.

    python python/bench_baseline.py --out results/baseline_Mac_bench.csv
    python python/bench_baseline.py --quick      # szybki test (2 powtorzenia, male pliki)

Eksperymenty (kolumna `experiment`):
    buffer    plik 100 MB, rozny rozmiar bufora
    filesize  wszystkie pliki z data/, bufor 1 MiB
Kazdy dla dwoch wersji (kolumna `mode`):
    seq       nasza implementacja AES, jeden watek bez OpenMP - T(1) dla S(p)
    openssl   OpenSSL EVP z akceleracja sprzetowa (AES-NI / ARMv8), jeden watek
"""
import argparse
import csv
import os
import platform
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
KEY = "2b7e151628aed2a6abf7158809cf4f3c"
CTR = "f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff"
MIB = 1 << 20
MODES = ("seq", "openssl")
FIELDS = ["experiment", "mode", "file", "run", "buffer", "bytes", "read_s",
          "kernel_s", "write_s", "total_s", "kernel_GBps", "total_GBps"]


def binary(mode):
    return ROOT / "build" / f"aes_ctr_{mode}"


def run_once(path, out, buffer, mode):
    cmd = [str(binary(mode)), "--in", str(path), "--out", str(out), "--key", KEY,
           "--counter", CTR, "--buffer", str(buffer)]
    line = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    return dict(kv.split("=", 1) for kv in line.split())


def probe(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def machine_info():
    info = {"platform": platform.platform(), "machine": platform.machine(),
            "logical_cpus": os.cpu_count(), "python": platform.python_version()}
    probes = {  # sysctl tylko na macOS, lscpu tylko na Linuksie; brakujace sa pomijane
        "cpu": ["sysctl", "-n", "machdep.cpu.brand_string"],
        "performance_cores": ["sysctl", "-n", "hw.perflevel0.physicalcpu"],
        "efficiency_cores": ["sysctl", "-n", "hw.perflevel1.physicalcpu"],
        "memory_bytes": ["sysctl", "-n", "hw.memsize"],
        "openssl_cli": ["openssl", "version"],
    }
    for name, cmd in probes.items():
        value = probe(cmd)
        if value:
            info[name] = value
    lscpu = probe(["lscpu"])
    if lscpu and "cpu" not in info:
        for line in lscpu.splitlines():
            if line.startswith("Model name:"):
                info["cpu"] = line.split(":", 1)[1].strip()
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", type=int, default=5, help="liczba pomiarow na konfiguracje")
    ap.add_argument("--warmup", type=int, default=1, help="przebiegi rozgrzewkowe (odrzucane)")
    ap.add_argument("--out", default=str(ROOT / "results" / "baseline_bench.csv"))
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()

    missing = [binary(m).name for m in MODES if not binary(m).exists()]
    if missing:
        sys.exit(f"brak {', '.join(missing)} - najpierw `make seq openssl`")
    big = DATA / ("file_10MB.bin" if args.quick else "file_100MB.bin")
    files = sorted(DATA.glob("file_*.bin"), key=lambda p: p.stat().st_size)
    if not big.exists() or not files:
        sys.exit("brak plikow wejsciowych - najpierw `python python/gen_data.py`")
    if args.quick:
        args.runs, files = 2, files[:3]

    configs = [("buffer", big, b) for b in (16384, 65536, MIB, 16 * MIB, 64 * MIB)]
    configs += [("filesize", f, MIB) for f in files]

    out_csv = Path(args.out)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    env_md = out_csv.with_name(out_csv.stem + "_env.md")
    env_md.write_text("".join(f"- {k}: {v}\n" for k, v in machine_info().items()))

    with tempfile.TemporaryDirectory() as tmp, open(out_csv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        enc = Path(tmp) / "out.bin"
        for exp, path, buffer in configs:
            for mode in MODES:
                for _ in range(args.warmup):
                    run_once(path, enc, buffer, mode)
                rows = []
                for r in range(args.runs):
                    row = run_once(path, enc, buffer, mode)
                    row.update(experiment=exp, mode=mode, file=path.name, run=r)
                    w.writerow(row)
                    rows.append(float(row["kernel_GBps"]))
                fh.flush()
                print(f"{exp:8} {mode:8} {path.name:15} buf={buffer:<9}"
                      f" jadro GB/s mediana={statistics.median(rows):.3f}"
                      f" min={min(rows):.3f} max={max(rows):.3f}")
    print(f"\nsurowe wyniki: {out_csv}\nmaszyna:       {env_md}")


if __name__ == "__main__":
    main()
