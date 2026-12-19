"""Memoire temporelle : regle, LIF/tanh, quantification, score."""
from __future__ import annotations

import numpy as np

import temporal as T


def test_rule_exact_and_shapes():
    for t in (8, 16):
        x, y = T.make(200 + t, 300, t)
        assert x.shape == (t, 300)
        assert y.shape == (300,)
        assert np.array_equal(T.rule(x), y)


def test_param_count_and_pack_roundtrip():
    P = T.init(0)
    assert T.param_count(P) == 1446
    q = T.unpack(T.pack(P))
    assert len(q) == 4
    for a, b in zip(P, q):
        assert a.shape == b.shape
        err = float(np.max(np.abs(a - b)))
        assert err <= float(np.max(np.abs(a))) / 127 + 1e-5


def test_tanh_learns_above_chance():
    P, epoch, best = T.train(0, "tanh", steps=100, n_val=200)
    assert best >= 80  # sur 200, la regle fait 200 ; le hasard ~33
    x, y = T.make(208, 200, 8)
    pred = T.predict(P, x, "tanh")
    assert T.score(pred, y)[0] > 80


def test_snn_runs_and_is_finite():
    P, epoch, best = T.train(0, "snn", steps=40, n_val=120)
    x, y = T.make(216, 120, 16)
    logits, states = T.forward(P, x, "snn")
    assert np.isfinite(logits).all()
    pred = logits.argmax(1)
    assert pred.shape == y.shape
    s = T.score(pred, y)
    assert len(s) == 3 and s[0] + s[1] + s[2] >= s[0]


def test_score_semantics():
    y = np.array([0, 5, 2, 5, 1])
    pred = np.array([0, 5, 3, 0, 5])
    # justes: indices 0,1 ; faux departs: pred != 5 sur vrai 5 -> aucun (pred 0 sur vrai 5? index 3: pred 0 !=5, y==5 -> oui)
    # omissions: pred == 5 sur vrai non-5 -> index 4
    assert T.score(pred, y) == [2, 1, 1]
