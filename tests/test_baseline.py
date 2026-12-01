"""Poprawnosc wersji sekwencyjnej i OpenSSL (najpierw `make seq openssl`)."""
import json
import subprocess
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

ROOT = Path(__file__).resolve().parent.parent
BINS = {name: ROOT / "build" / f"aes_ctr_{name}" for name in ("seq", "openssl")}
VECTORS = json.loads((ROOT / "data" / "vectors" / "aes-ctr.json").read_text())
KEY = "2b7e151628aed2a6abf7158809cf4f3c"
CTR = "f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff"


@pytest.fixture(params=list(BINS))
def name(request):
    """Kazdy test leci dla obu programow; niezbudowany jest pomijany osobno."""
    if not BINS[request.param].exists():
        pytest.skip(f"brak {BINS[request.param].name}")
    return request.param


def run(tmp_path, name, data, key=KEY, ctr=CTR, buffer=1 << 20):
    src, dst = tmp_path / "in.bin", tmp_path / "out.bin"
    src.write_bytes(data)
    cmd = [str(BINS[name]), "--in", str(src), "--out", str(dst), "--key", key,
           "--counter", ctr, "--buffer", str(buffer)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc, (dst.read_bytes() if dst.exists() else b"")


def ref(data, key=KEY, ctr=CTR):
    return Cipher(algorithms.AES(bytes.fromhex(key)), modes.CTR(bytes.fromhex(ctr))).encryptor().update(data)


def pattern(n):
    return bytes((i * 131 + 7) % 256 for i in range(n))


@pytest.mark.parametrize("v", VECTORS, ids=[v["name"] for v in VECTORS])
def test_published_vectors(tmp_path, name, v):
    proc, out = run(tmp_path, name, bytes.fromhex(v["plaintext"]), v["key"], v["counter"])
    assert proc.returncode == 0, proc.stderr
    assert out.hex() == v["ciphertext"]


# 0: pusty plik; 1, 15, 17: niepelny blok; 4096 + 5: niepelny blok po kilku buforach
@pytest.mark.parametrize("buffer", [16, 1024, 1 << 20])
@pytest.mark.parametrize("size", [0, 1, 15, 16, 17, 4096 + 5, 300_000])
def test_matches_library_and_round_trips(tmp_path, name, size, buffer):
    data = pattern(size)
    proc, enc = run(tmp_path, name, data, buffer=buffer)
    assert proc.returncode == 0, proc.stderr
    assert enc == ref(data)
    proc, dec = run(tmp_path, name, enc, buffer=buffer)
    assert proc.returncode == 0, proc.stderr
    assert dec == data


def test_counter_carry_across_64_bits(tmp_path, name):
    # przeniesienie z dolnych 64 bitow licznika do gornych w srodku pliku
    ctr = "00" * 8 + "ff" * 7 + "fe"
    data = pattern(100)
    _, enc = run(tmp_path, name, data, ctr=ctr, buffer=32)
    assert enc == ref(data, ctr=ctr)


def test_counter_wraparound_is_rejected(tmp_path, name):
    # 2 bloki od licznika 2^128 - 1: drugi dostalby licznik 0
    proc, _ = run(tmp_path, name, pattern(32), ctr="ff" * 16)
    assert proc.returncode != 0
