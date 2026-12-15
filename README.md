# AES-CTR - równoległe szyfrowanie plików (PRiR, projekt C01)

Równoległe szyfrowanie/deszyfrowanie plików AES-CTR w trzech wersjach: **OpenMP**, **MPI**, **CUDA**, ze wspólnym kodem w `src/common/`. Wszystko uruchamiamy w Dockerze (CUDA 12.4 + Ubuntu 22.04, gcc, OpenMPI, Python 3).

## 1. Stan projektu

| Element | Stan |
|---|---|
| `src/common/` (AES-128/192/256, CLI, I/O, czas, GB/s) | gotowe, zweryfikowane z `cryptography` |
| `src/seq/main.c` (wersja sekwencyjna, referencja) i `src/openssl/main.c` (punkt odniesienia OpenSSL) | gotowe; testy w `tests/test_baseline.py`, pomiary w sekcji 4.8 |
| `src/cuda/main.cu` | gotowe: tryb pojedynczy i podwójne buforowanie (`--double 1`) |
| `src/openmp/main.c` | gotowe: tryb pojedynczy i podwójne buforowanie (`--double 1`); testy w `tests/test_openmp.py` |
| `src/mpi/main.c` | gotowe: procesy na jednej maszynie i kilka maszyn (hostfile, wagi rang); testy w `tests/test_mpi.py`; pomiary na jednej maszynie (Mac i Windows), uruchomienie na kilku maszynach przygotowane, ale niezmierzone (sekcja 4.7) |
| Dane testowe, wektory NIST/RFC, `verify.py`, skrypt `run_all.sh` | gotowe |
| Benchmarki OpenMP (`python/bench_openmp.py`, `python/plot_openmp.py`) | gotowe (sekcja 4.5) |
| Testy i benchmarki CUDA (`tests/test_cuda.py`, `python/bench_cuda.py`, `python/plot_cuda.py`) | gotowe (sekcja 4.6), wyniki z RTX 3060 |
| Benchmarki MPI (`python/bench_mpi.py`, `python/plot_mpi.py`) | gotowe (sekcja 4.7), wyniki z Windowsa (`mpi_*`) i Maca (`mpi_Mac_*`) |
| Pomiary sekwencyjne i OpenSSL na obu maszynach | gotowe (sekcja 4.8), wyniki z Maca (`baseline_Mac_*`) i Windowsa (`baseline_windows_inside_docker_*`) |
| Raport | gotowy (Overleaf) |

Spis plików z wynikami (która maszyna, jakie warunki): `results/README.md`.

## 2. Struktura
- `src/common/` - wspólny kod: `aes_ctr.c` (AES-CTR), `cli.c` (argumenty), `fileio.c` (I/O z offsetem), `timer.c` (czas i raport GB/s)
- `src/openmp/`, `src/mpi/`, `src/cuda/` - tylko kod równoległości danej wersji
- `src/seq/` - wersja sekwencyjna na wspólnym kodzie (T(1) dla przyspieszenia), `src/openssl/` - ten sam potok na OpenSSL EVP
- `scripts/run_all.sh` - uruchamia wersje na wszystkich danych i sprawdza poprawność
- `python/` - `gen_data.py` (dane), `verify.py` (weryfikacja z biblioteką)
- `tests/` - testy środowiska i wektorów testowych
- `data/` - pliki wejściowe (`*.bin` w `.gitignore`) i wektory `data/vectors/aes-ctr.json`
- `results/` - wyniki (`run.txt` dopisuje `run_all.sh`); `report/` - raport
- `Makefile` - buduje do `build/`

## 3. Pierwsze uruchomienie

### Wariant A: Docker (zalecany - pełne środowisko)
Wymagania: uruchomiony Docker Desktop, sterownik NVIDIA z obsługą GPU w Dockerze (WSL2).
```
docker compose build                  # tylko za pierwszym razem (kilka-kilkanaście minut)
docker compose run --rm dev           # powłoka w kontenerze (/workspace = ten folder)
```
Dalsze komendy w tym README (`python3`, `make`, `bash`, `mpirun`) wpisujemy **w tej powłoce kontenera**, nie w PowerShellu.
```
python3 python/gen_data.py            # generuje 5 plików testowych w data/
pytest tests                          # test środowiska + wektory testowe
make                                  # buduje openmp, mpi i cuda do build/
```

### Wariant B: lokalnie w Pythonie (PowerShell, bez Dockera)
Wystarczy do danych, wektorów testowych i `verify.py`. OpenMP, MPI i CUDA wymagają Dockera.
```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install numpy cryptography pytest matplotlib
python python/gen_data.py
pytest tests/test_vectors.py
```

## 4. Uruchamianie - od najprostszego

### 4.1. Jedna komenda: wszystko na wszystkich danych
W kontenerze (buduje, uruchamia, deszyfruje i sprawdza każdy plik):
```
bash scripts/run_all.sh
```
Wypisuje po każdym uruchomieniu linię z wynikami, `round-trip OK` (deszyfrowanie odtwarza plik) i `OK` z `verify.py` (zgodność z biblioteką). Wyniki są dopisywane do `results/run.txt`.

Opcje (wszystkie opcjonalne):

| Flaga | Znaczenie | Domyślnie |
|---|---|---|
| `-v openmp\|mpi\|cuda\|all` | wersja | `all` |
| `-d 0\|1\|both` | buforowanie: 0 pojedyncze, 1 podwójne, `both` oba | `both` |
| `-b BAJTY` | rozmiar bufora (wielokrotność 16) | `1048576` |
| `-t N` | wątki OpenMP / procesy MPI | `4` |
| `-f WZORZEC` | pliki wejściowe | `data/file_*.bin` |

Przykłady:
```
bash scripts/run_all.sh -v cuda -d both            # CUDA: pojedyncze vs podwójne
bash scripts/run_all.sh -v openmp -d 0 -t 8        # OpenMP, 8 wątków
bash scripts/run_all.sh -v mpi -t 4                # MPI, 4 procesy
bash scripts/run_all.sh -b 65536 -f data/file_100MB.bin   # inny bufor, jeden plik
```

### 4.2. Pojedyncze polecenia
Klucz i licznik poniżej są przykładowe.
```
K=2b7e151628aed2a6abf7158809cf4f3c; C=f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff

./build/aes_ctr_openmp --in data/file_10MB.bin --out results/10MB.enc --key $K --counter $C --buffer 1048576 --threads 4
mpirun --allow-run-as-root -n 4 ./build/aes_ctr_mpi --in data/file_10MB.bin --out results/10MB.enc --key $K --counter $C
./build/aes_ctr_cuda --in data/file_10MB.bin --out results/10MB.enc --key $K --counter $C --buffer 16777216
```
Podwójne buforowanie (zakres 2 osób): dodaj `--double 1`.

Deszyfrowanie = to samo polecenie na pliku zaszyfrowanym (CTR jest symetryczny):
```
./build/aes_ctr_cuda --in results/10MB.enc --out results/10MB.dec --key $K --counter $C
```
Weryfikacja:
```
python3 python/verify.py enc data/file_10MB.bin results/10MB.enc $K $C    # zgodność z biblioteką
python3 python/verify.py dec data/file_10MB.bin results/10MB.dec $K $C    # odzyskanie pliku
```

### 4.3. Argumenty programów
Wszystkie wersje mają te same argumenty:
```
aes_ctr_<wersja> --in PLIK --out PLIK --key HEX(32|48|64) --counter HEX(32) [--buffer BAJTY=1048576] [--threads N] [--double 0|1]
```
- `--key`: AES-128/192/256; `--counter`: początkowy 128-bitowy blok licznika; `--buffer`: wielokrotność 16.
- `--double`: 0 = synchroniczne bufory (zakres 1 osoby), 1 = podwójne buforowanie (zakres 2 osób).
- Blok `i` używa licznika `counter + i` (big-endian); program odrzuca plik, przy którym licznik by się zawinął. Ostatni niepełny blok jest obsługiwany.

### 4.4. Wynik programu
Jedna linia `klucz=wartość`: czasy faz (`read_s`, `h2d_s`, `kernel_s`, `d2h_s`, `write_s`, `total_s`), `kernel_GBps` (sam rdzeń) i `total_GBps` (cały potok). Pomiar jest tylko akumulowany w `run_stats` i wypisywany po zakończeniu pracy, więc nie zaburza szyfrowania. Przy podwójnym buforowaniu `total_s` jest mniejsze niż suma faz (fazy się nakładają).

### 4.5. OpenMP: budowanie poza Dockerem, testy i pomiary
OpenMP nie wymaga Dockera. Na macOS `gcc` to Apple clang bez `-fopenmp`, więc potrzebny jest gcc z Homebrew (`brew install gcc`):
```
make openmp CC=gcc-16                 # numer wersji: ls $(brew --prefix)/bin/gcc-*
pytest tests/test_openmp.py           # wektory NIST/RFC, zgodność z biblioteką, round-trip, oba tryby --double
python python/bench_openmp.py         # rozgrzewka + 5 pomiarów każdej konfiguracji -> results/openmp_bench.csv
python python/plot_openmp.py          # mediany i rozrzut -> results/plots/openmp_*.png, results/openmp_summary.csv
```
`bench_openmp.py` mierzy trzy serie: liczbę wątków (S(p), E(p)), rozmiar bufora i rozmiar pliku, każdą dla trzech potoków: `sync-static`, `sync-dynamic` i `double`. Konfigurację maszyny zapisuje do `results/openmp_bench_env.md`.

Sposób przydziału bloków w trybie `--double 0` wybiera zmienna `OMP_SCHEDULE` (domyślnie `static`), np. `OMP_SCHEDULE=dynamic,256 ./build/aes_ctr_openmp ...`.

### 4.6. CUDA: testy i pomiary
Wymaga GPU NVIDIA i `nvcc` (w kontenerze Docker):
```
make cuda
pytest tests/test_cuda.py             # wektory NIST/RFC, zgodność z biblioteką, round-trip, oba tryby --double
python3 python/bench_cuda.py          # rozgrzewka + 5 pomiarów każdej konfiguracji -> results/cuda_bench.csv
python3 python/plot_cuda.py           # mediany i rozrzut -> results/plots/cuda_*.png, results/cuda_summary.csv
```
`bench_cuda.py` mierzy rozmiar partii (bufora) i rozmiar pliku dla dwóch potoków: `sync` (`--double 0`) i `double` (`--double 1`). Zapisuje czasy H2D, kernela i D2H oraz GB/s samego jądra i całego potoku; konfigurację GPU zapisuje do `results/cuda_bench_env.md`. `plot_cuda.py` rysuje też podział czasu na fazy (`cuda_phases.png`).

Dane w folderze Windows zamontowanym w kontenerze czytają się bardzo wolno (odczyt 100 MB ok. 0,23 s), co ogranicza cały potok. Pomiar z danymi wewnątrz kontenera:
```
cp -r /workspace /tmp/aes && cd /tmp/aes
python3 python/gen_data.py && make cuda
python3 python/bench_cuda.py --out results/cuda_windows_inside_docker_bench.csv
python3 python/plot_cuda.py results/cuda_windows_inside_docker_bench.csv
```
Potem skopiuj wyniki z `/tmp/aes/results/` z powrotem do `/workspace/results/`. `python3 python/plot_cuda_compare.py` rysuje obie serie na wspólnych wykresach (`results/plots/cuda_docker_compare_*.png`, wymaga `pandas`).

### 4.7. MPI: procesy i kilka maszyn
Plik czyta i zapisuje tylko rank 0 (`Scatterv` rozsyła partię, `Gatherv` zbiera wynik), więc pozostałe maszyny nie potrzebują dostępu do plików. `h2d_s` to dystrybucja, `d2h_s` zbieranie, a czasy faz to maksimum po rangach.

Procesy na jednej maszynie (w kontenerze):
```
make mpi
pytest tests/test_mpi.py
mpirun --allow-run-as-root --oversubscribe -n 4 ./build/aes_ctr_mpi --in data/file_10MB.bin --out results/10MB.enc --key $K --counter $C
```
Kilka maszyn (np. BeagleBone; w projekcie nie udało się tego zmierzyć, bo kontener w WSL2 nie jest osiągalny z innych maszyn bez dodatkowej konfiguracji sieci): na każdej zbuduj `make mpi` (ta sama wersja OpenMPI, SSH bez hasła, ta sama ścieżka do binarki), skopiuj `scripts/hosts.example` i wpisz adresy:
```
AES_MPI_WEIGHTS=6,1 mpirun --hostfile hosts -x AES_MPI_WEIGHTS -n 2 ./build/aes_ctr_mpi --in ... --out ... --key $K --counter $C
```
`AES_MPI_WEIGHTS` to wagi rang (domyślnie równe): wolniejsza maszyna dostaje proporcjonalnie mniejszy zakres każdej partii. `--buffer` musi być mniejszy niż 2 GiB.

Pomiary i wykresy:
```
python3 python/bench_mpi.py           # liczba procesów, rozmiar partii i pliku, sync vs double -> results/mpi_bench.csv
python3 python/plot_mpi.py            # -> results/plots/mpi_{scaling,buffer,filesize,phases}.png, results/mpi_summary.csv
python3 python/bench_mpi.py --hostfile hosts --procs 2 --weights 6,1 --out results/mpi_nodes_bench.csv   # kilka maszyn
python3 python/plot_mpi.py results/mpi_nodes_bench.csv
```
`mpi_phases.png` pokazuje koszt dystrybucji i zbierania względem szyfrowania.

### 4.8. Wersja sekwencyjna i OpenSSL (punkt odniesienia)
Obie działają w jednym wątku, z tym samym potokiem i raportem co pozostałe wersje. OpenSSL korzysta z akceleracji sprzętowej AES (AES-NI na x86, rozszerzenia ARMv8 na Apple Silicon). Na macOS potrzebny jest `brew install openssl@3` - Makefile sam znajdzie go przez `brew --prefix`.
```
make seq openssl
pytest tests/test_baseline.py
python python/bench_baseline.py --out results/baseline_Mac_bench.csv       # na Windowsie/Dockerze: baseline_Windows_bench.csv
python python/plot_baseline.py results/baseline_Mac_bench.csv              # -> results/plots/baseline_Mac_*.png
```

### 4.9. Porównanie wszystkich wersji
Po zebraniu wyników wszystkich wersji z obu maszyn:
```
python python/plot_compare.py      # czas jądra i całego potoku dla pliku 100 MB -> results/plots/compare_times.png
```
Dla każdej wersji brana jest konfiguracja z najkrótszą medianą, osobno dla jądra i całego potoku.

## 5. Dla piszących kod

### Kolejność wywołań funkcji z `src/common/`
```
cli_parse(argc, argv, &a)                       // argumenty
aes_key_init(&key, a.key, a.key_len)            // klucz (raz, przed częścią równoległą)
size = file_size(a.in_path); cli_check_counter_range(&a, (size+15)/16)
file_open / file_read_at / file_write_at        // I/O z offsetem
aes_ctr_xcrypt(&key, a.counter, first_block, in, out, len)   // first_block = offset/16
stats_reset(&st); st.kernel_s += ...; stats_report(&st, "openmp", workers, a.buffer_size)
```
Opisy funkcji są w nagłówkach `src/common/*.h`. Kroki 1-5 (konfiguracja, start pomiaru, pętla po partiach, koniec i raport, deszyfrowanie) opisują komentarze w `main` każdej wersji; `src/cuda/main.cu` jest działającym wzorcem.


## 6. Wektory testowe
`data/vectors/aes-ctr.json` zawiera wektory AES-128 CTR (klucz, początkowy blok licznika, plaintext, ciphertext, hex):
- NIST SP 800-38A, F.5.1 (4 bloki),
- RFC 3686, Test Vector #1 i #2 (blok licznika = nonce ‖ IV ‖ `00000001`).

`tests/test_vectors.py` sprawdza na nich implementację referencyjną; kolejne wersje mają być testowane tymi samymi wektorami.

## 7. Dane testowe (`data/`)
`python3 python/gen_data.py` generuje 5 plików (ustalony seed): `file_15KB.bin` (15 KiB + 5 B, test niepełnego bloku), `file_100KB.bin`, `file_1MB.bin`, `file_10MB.bin`, `file_100MB.bin`.
