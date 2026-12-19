"""Export C et execution des binaires de test compiles (MLP + GRU)."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import numpy as np

import bpe
import export_c
import gru_token as g
import mlp_byte

HERE = Path(__file__).resolve().parent
C_DIR = HERE / "c"


def _compiler() -> str:
    cc = os.environ.get("CC") or shutil.which("gcc") or shutil.which("clang") or shutil.which("cc")
    if not cc:
        raise RuntimeError("aucun compilateur C trouve")
    return cc


def _compile_and_run(src: Path, include: Path, out: Path) -> str:
    exe = out.with_suffix(".exe" if os.name == "nt" else "")
    cmd = [_compiler(), "-O2", "-ffp-contract=off", "-I", str(include),
           str(src), "-lm", "-o", str(exe)]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    res = subprocess.run([str(exe)], check=True, capture_output=True, text=True)
    return res.stdout.strip()


def test_mlp_c_matches_python_q8(tmp_path, splits):
    train_s, _ = splits
    data = mlp_byte.pairs(train_s[:10])
    P = mlp_byte.train(data, seed=0, epochs=1)
    out = tmp_path / "c"
    export_c.export_mlp(P, out, n_vectors=12)
    res = _compile_and_run(C_DIR / "mlp_c_test.c", out, tmp_path / "mlp_c_test")
    assert "MLP C ok : 12/12" in res, res


def test_gru_c_matches_python_q8(tmp_path):
    train_s = ["Le petit chat noir dort sur le tapis. " * 4,
               "La petite fille joue dans le jardin avec son chien. " * 4]
    tok = bpe.train_bpe(train_s, vocab_size=260)
    stream = g.token_stream(tok, train_s)
    chunks = g.make_chunks(stream, seq=8)
    P = g.init_params(tok["vocab_size"], emb=8, hid=16, seed=1)
    g.train(P, chunks, epochs=2, batch=8, lr=5e-3, seed=1)
    out = tmp_path / "c"
    export_c.export_gru(P, tok, out, prompt="Le petit", max_new=8)
    res = _compile_and_run(C_DIR / "gru_c_test.c", out, tmp_path / "gru_c_test")
    assert "GRU C ok" in res, res
