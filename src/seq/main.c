/* AES-CTR, wersja sekwencyjna (implementacja referencyjna).
 * Ten sam potok co OpenMP z --double 0, ale bez OpenMP: daje T(1) do S(p) bez
 * narzutu biblioteki watkow. --threads i --double sa ignorowane. */
#include <stdio.h>
#include <stdlib.h>
#include "../common/aes_ctr.h"
#include "../common/cli.h"
#include "../common/fileio.h"
#include "../common/timer.h"

int main(int argc, char **argv) {
    cli_args a;
    if (cli_parse(argc, argv, &a)) return 1;
    run_stats st;
    stats_reset(&st);

    aes_key key;
    if (aes_key_init(&key, a.key, a.key_len)) {
        fprintf(stderr, "Blad: niepoprawny klucz.\n");
        return 1;
    }
    int64_t size = file_size(a.in_path);
    if (size < 0) {
        perror(a.in_path);
        return 1;
    }
    if (cli_check_counter_range(&a, ((uint64_t)size + AES_BLOCK - 1) / AES_BLOCK)) return 1;

    FILE *fi = file_open(a.in_path, "rb");
    if (!fi) return 1;
    FILE *fo = file_open(a.out_path, "wb");
    if (!fo) {
        fclose(fi);
        return 1;
    }
    uint8_t *in = malloc(a.buffer_size), *out = malloc(a.buffer_size);
    int rc = 0;
    if (!in || !out) {
        fprintf(stderr, "Blad: brak pamieci na bufory.\n");
        rc = 1;
    }

    double t_total = now_sec();
    for (uint64_t off = 0; !rc && off < (uint64_t)size;) {
        uint64_t left = (uint64_t)size - off;
        size_t n = left < a.buffer_size ? (size_t)left : a.buffer_size;

        double t = now_sec();
        size_t got = file_read_at(fi, off, in, n);
        st.read_s += now_sec() - t;
        if (got != n) {
            fprintf(stderr, "Blad odczytu: oczekiwano %zu B, odczytano %zu B.\n", n, got);
            rc = 1;
            break;
        }

        t = now_sec();
        aes_ctr_xcrypt(&key, a.counter, off / AES_BLOCK, in, out, n);
        st.kernel_s += now_sec() - t;

        t = now_sec();
        size_t put = file_write_at(fo, off, out, n);
        st.write_s += now_sec() - t;
        if (put != n) {
            fprintf(stderr, "Blad zapisu: oczekiwano %zu B, zapisano %zu B.\n", n, put);
            rc = 1;
            break;
        }
        off += n;
        st.bytes += n;
    }
    /* koncowka wyniku moze jeszcze lezec w buforze stdio - fflush w ramach total_s */
    if (!rc && fflush(fo) != 0) {
        perror("Blad oprozniania bufora wyjsciowego");
        rc = 1;
    }
    st.total_s = now_sec() - t_total;

    if (fclose(fo) != 0) {
        perror("Blad zamykania pliku wyjsciowego");
        rc = 1;
    }
    fclose(fi);
    free(in);
    free(out);
    if (!rc) stats_report(&st, "seq", 1, a.buffer_size);
    return rc;
}
