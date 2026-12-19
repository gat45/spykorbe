"""Routeur d'intentions : jeu de donnees, tete lexicale, sortie valide."""
from __future__ import annotations

import numpy as np

import mlp_byte
import router


def test_dataset_sizes_and_disjoint():
    train, test = router.build_dataset()
    assert len(train) == 120 and len(test) == 24
    assert len(router.LABELS) == 6
    assert not {router.norm(s) for s, _ in test} & {router.norm(s) for s, _ in train}
    counts = {}
    for _, j in train:
        counts[j] = counts.get(j, 0) + 1
    assert sorted(counts.values()) == [20] * 6


def test_features_normalized():
    x = router.features("Quelle heure est-il ?")
    assert x.shape == (512,)
    assert x.min() >= 0
    assert abs(np.linalg.norm(x) - 1.0) < 1e-9


def test_lexical_head_alone():
    train, test = router.build_dataset()
    rng = np.random.default_rng(0)
    P = [rng.normal(0, .1, s).astype(np.float32) for s in mlp_byte.SHAPES]
    r = router.Router(P, heads=("char", "lexical")).fit(train)
    correct = sum(r.route(s) == j for s, j in test)
    # La tete lexicale seule fait 7/24 ; la combinaison doit nettement depasser.
    assert correct >= 16


def test_language_head_shape_and_route():
    train, test = router.build_dataset()
    P = mlp_byte.init(0)
    r = router.Router(P, heads=("char", "language", "lexical")).fit(train, epochs=20)
    vec = r.vector(test[0][0])
    assert vec.shape == (512 + 64 + 512,)
    pred = r.route(test[0][0])
    assert 0 <= pred < len(router.LABELS)
