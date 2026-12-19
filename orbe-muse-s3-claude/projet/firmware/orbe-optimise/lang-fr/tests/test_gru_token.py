"""GRU token : gradient, apprentissage, Q8, sauvegarde, generation."""
from __future__ import annotations

import numpy as np

import bpe
import gru_token as g


def test_gradient_check_float64():
    P = g.init_params(11, emb=4, hid=5, seed=3)
    P = {k: v.astype(np.float64) for k, v in P.items()}
    for k in ("Wo", "Uz", "Ur", "Un", "Wz", "Wr", "Wn"):
        P[k] *= 0.5
    x = np.array([[1, 2, 3, 4, 0], [5, 6, 7, 8, 9]], dtype=np.int64)
    y = np.array([[2, 3, 4, 0, 5], [6, 7, 8, 9, 1]], dtype=np.int64)
    loss, grads = g.loss_and_grad(P, x, y)
    rng = np.random.default_rng(0)
    for k in g.PARAM_NAMES:
        v = P[k]
        for _ in range(4):
            idx = tuple(int(rng.integers(0, d)) for d in v.shape)
            old = v[idx]
            eps = 1e-6
            v[idx] = old + eps
            lp, _ = g.loss_and_grad(P, x, y)
            v[idx] = old - eps
            lm, _ = g.loss_and_grad(P, x, y)
            v[idx] = old
            num = (lp - lm) / (2 * eps)
            denom = max(1e-5, abs(num) + abs(grads[k][idx]))
            assert abs(num - grads[k][idx]) / denom < 2e-2, k


def test_training_reduces_loss_on_small_stream():
    rng = np.random.default_rng(0)
    stream = np.array([(i * 7) % 13 for i in range(2000)], dtype=np.int64)
    chunks = g.make_chunks(stream, seq=8)
    P = g.init_params(13, emb=8, hid=16, seed=0)
    before = g.bits_per_token(P, chunks)
    g.train(P, chunks, epochs=3, batch=16, lr=1e-2, seed=0)
    after = g.bits_per_token(P, chunks)
    assert after < before


def test_param_count_and_q8():
    P = g.init_params(512)
    assert g.param_count(P) == 42640
    Q, scales = g.quantize_q8(P)
    D = g.dequantize(Q, scales)
    for k in P:
        assert Q[k].dtype == np.int8
        assert Q[k].min() >= -127 and Q[k].max() <= 127
        assert np.max(np.abs(D[k] - P[k])) <= np.max(np.abs(P[k])) / 127 + 1e-6


def test_save_load_generate(tmp_path):
    train_s = ["Le petit chat noir dort sur le tapis. " * 4,
               "La petite fille joue dans le jardin avec son chien. " * 4]
    tok = bpe.train_bpe(train_s, vocab_size=260)
    stream = g.token_stream(tok, train_s)
    chunks = g.make_chunks(stream, seq=8)
    P = g.init_params(tok["vocab_size"], emb=8, hid=16, seed=1)
    g.train(P, chunks, epochs=2, batch=8, lr=5e-3, seed=1)
    path = tmp_path / "g.npz"
    g.save_npz(P, tok, path)
    P2, tok2, meta = g.load_npz(path)
    assert meta["vocab"] == tok["vocab_size"]
    assert meta["hid"] == 16
    assert g.bpe.encode("Le petit chat", tok2) == g.bpe.encode("Le petit chat", tok)
    # Meme entree -> meme sortie gloutonne apres rechargement quantifie.
    txt = g.generate(P2, tok2, "Le petit", max_new=12, greedy=True)
    assert isinstance(txt, str) and len(txt) >= 6
    txt2 = g.generate(P2, tok2, "Le petit", max_new=12, greedy=True)
    assert txt == txt2
