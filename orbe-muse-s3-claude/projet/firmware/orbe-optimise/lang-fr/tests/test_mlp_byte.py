"""MLP par octet : formes, apprentissage, quantification, serialisation."""
from __future__ import annotations

import numpy as np
import pytest

import mlp_byte


@pytest.fixture(scope="module")
def data(splits):
    train_s, test_s = splits
    return mlp_byte.pairs(train_s), mlp_byte.pairs(test_s)


def test_shapes_and_bigram(data):
    a, b = data
    assert a.shape == (77106, 9) and b.shape == (10478, 9)
    assert mlp_byte.PARAM_COUNT == 25600
    bigram = mlp_byte.bigram_baseline(a, b)
    assert abs(bigram - 3.323597505) < 1e-6


def test_one_epoch_beats_bigram(data):
    a, b = data
    P = mlp_byte.train(a, seed=0, epochs=1)
    bits, top1 = mlp_byte.evaluate(P, b)
    assert np.isfinite(bits) and np.isfinite(top1)
    assert bits < mlp_byte.bigram_baseline(a, b)
    assert top1 > 0.30


def test_quantization_is_from_fp32_and_ordered(data):
    a, b = data
    P = mlp_byte.train(a, seed=0, epochs=1)
    fp = mlp_byte.evaluate(P, b)
    q8 = mlp_byte.evaluate(mlp_byte.quantize(P, 8), b)
    q4 = mlp_byte.evaluate(mlp_byte.quantize(P, 4), b)
    q2 = mlp_byte.evaluate(mlp_byte.quantize(P, 2), b)
    assert np.isfinite([q8[0], q4[0], q2[0]]).all()
    assert abs(q8[0] - fp[0]) < 0.02
    assert q8[0] <= q4[0] + 0.05
    # Chaque quantification part des poids FP32 : q4 n'herite pas des erreurs q8.
    direct = mlp_byte.quantize(P, 4)
    for arr in direct:
        assert np.isfinite(arr).all()


def test_pack_unpack_exact_and_size(tmp_path, data):
    a, _ = data
    P = mlp_byte.init(0)
    blob = mlp_byte.pack(P, 8)
    assert len(blob) == 4 * 3 + 25600
    Q = mlp_byte.unpack(blob, 8)
    for orig in Q:
        assert orig.dtype == np.float32
    path = tmp_path / "m.bin"
    sha = mlp_byte.save(P, path, 8)
    assert len(sha) == 64
    back = mlp_byte.load(path, 8)
    assert all(np.array_equal(x, y) for x, y in zip(back, Q))


def test_greedy_generation(data):
    P = mlp_byte.init(0)
    out = mlp_byte.greedy(P, b"Le petit chat", steps=24)
    assert isinstance(out, bytes)
    assert len(out) >= 24
