# Wyniki pomiarów

Każdy zestaw to surowe pomiary (`*_bench*.csv`, 5 przebiegów na konfigurację), tabela median (`*_summary*.csv`), opis maszyny (`*_env*.md`) i wykresy w `plots/`.

| Wersja | Maszyna | Dane wejściowe | Pliki |
|---|---|---|---|
| OpenMP | Mac (Apple M5) | dysk lokalny | `openmp_*_Mac.*`, `plots/openmp_*_Mac.png` |
| OpenMP | Windows (i7-12700F, Docker w WSL2) | folder Windows zamontowany w kontenerze | `openmp_*_Windows.*`, `plots/openmp_*_Windows.png` |
| MPI | Mac | dysk lokalny | `mpi_Mac_*`, `plots/mpi_Mac_*.png` |
| MPI | Windows | folder Windows zamontowany w kontenerze | `mpi_bench.csv`, `mpi_summary.csv`, `mpi_bench_env.md`, `plots/mpi_{scaling,buffer,filesize,phases}.png` |
| CUDA | Windows (RTX 3060) | folder Windows zamontowany w kontenerze | `cuda_bench.csv`, `cuda_summary.csv`, `cuda_bench_env.md`, `plots/cuda_{buffer,filesize,phases}.png` |
| CUDA | Windows (RTX 3060) | `/tmp` wewnątrz kontenera | `cuda_windows_inside_docker_*`, `plots/cuda_windows_inside_docker_*.png` |
| CUDA, porównanie obu serii | Windows | oba warianty | `plots/cuda_docker_compare_*.png` |
| sekwencyjna i OpenSSL | Mac | dysk lokalny | `baseline_Mac_*`, `plots/baseline_Mac_*.png` |
| sekwencyjna i OpenSSL | Windows | folder Windows zamontowany w kontenerze | `baseline_windows_inside_docker_*`, `plots/baseline_windows_inside_docker_*.png` |
| wszystkie wersje, porównanie czasów | Mac i Windows | jak w wierszach powyżej | `plots/compare_times.png` |

Pliki z nazwą `windows_inside_docker` pochodzą z kontenera Docker, ale tylko seria CUDA czytała dane z `/tmp`. Wersje sekwencyjna i OpenSSL czytały z zamontowanego folderu Windows (odczyt 100 MB ok. 0,24 s), tak jak OpenMP, MPI i pierwsza seria CUDA.
