/* AES-CTR przez OpenSSL EVP - punkt odniesienia z akceleracja sprzetowa
 * (AES-NI na x86, rozszerzenia kryptograficzne ARMv8 na Apple Silicon).
 * Jeden watek, ten sam potok i ten sam format raportu co pozostale wersje. */
#include <openssl/evp.h>
#include <stdio.h>
#include <stdlib.h>
#include "../common/aes_ctr.h"
#include "../common/cli.h"
#include "../common/fileio.h"
#include "../common/timer.h"

#define MAX_UPDATE ((size_t)1 << 30)

static const EVP_CIPHER *ctr_cipher(size_t key_len) {
    switch (key_len) {
    case 16: return EVP_aes_128_ctr();
    case 24: return EVP_aes_192_ctr();
    case 32: return EVP_aes_256_ctr();
    default: return NULL;
    }
}

int main(int argc, char **argv) {
    cli_args a;
    if (cli_parse(argc, argv, &a)) return 1;
    run_stats st;
    stats_reset(&st);

    const EVP_CIPHER *cipher = ctr_cipher(a.key_len);
    int64_t size = file_size(a.in_path);
    if (!cipher) {
        fprintf(stderr, "Blad: niepoprawny klucz.\n");
        return 1;
    }
    if (size < 0) {
        perror(a.in_path);
        return 1;
    }
    /* OpenSSL zawija licznik po cichu (mod 2^128); odrzucamy to tak jak inne wersje. */
    if (cli_check_counter_range(&a, ((uint64_t)size + AES_BLOCK - 1) / AES_BLOCK)) return 1;

    FILE *fi = file_open(a.in_path, "rb");
    if (!fi) return 1;
    FILE *fo = file_open(a.out_path, "wb");
    if (!fo) {
        fclose(fi);
        return 1;
    }
    uint8_t *in = malloc(a.buffer_size), *out = malloc(a.buffer_size);
    /* IV w trybie CTR = poczatkowy blok licznika. Kontekst przechodzi przez kolejne
     * bufory, wiec licznik kontynuuje sie sam - bufory musza isc po kolei. */
    EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();
    int rc = 0;
    if (!in || !out || !ctx || EVP_EncryptInit_ex(ctx, cipher, NULL, a.key, a.counter) != 1) {
        fprintf(stderr, "Blad: inicjalizacja OpenSSL lub brak pamieci.\n");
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

        /* EVP_EncryptUpdate przyjmuje dlugosc jako int - bufor ponad 1 GiB dzielimy */
        int ok = 1;
        t = now_sec();
        for (size_t done = 0; ok && done < n;) {
            size_t part = n - done < MAX_UPDATE ? n - done : MAX_UPDATE;
            int outl = 0;
            ok = EVP_EncryptUpdate(ctx, out + done, &outl, in + done, (int)part) == 1 &&
                 (size_t)outl == part;
            done += part;
        }
        st.kernel_s += now_sec() - t;
        if (!ok) {
            fprintf(stderr, "Blad: EVP_EncryptUpdate.\n");
            rc = 1;
            break;
        }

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
    if (!rc && fflush(fo) != 0) {
        perror("Blad oprozniania bufora wyjsciowego");
        rc = 1;
    }
    st.total_s = now_sec() - t_total;

    EVP_CIPHER_CTX_free(ctx);
    if (fclose(fo) != 0) {
        perror("Blad zamykania pliku wyjsciowego");
        rc = 1;
    }
    fclose(fi);
    free(in);
    free(out);
    if (!rc) stats_report(&st, "openssl", 1, a.buffer_size);
    return rc;
}
