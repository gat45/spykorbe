"""Routeur d'intentions : caracteres + etat du MLP + mot final.

6 intentions : batterie, meteo, heure, calcul, recherche, abstention.
120 phrases d'apprentissage (6 x 4 x 5 prefixes), 24 formulations de test
disjointes apres normalisation. Classifieur lineaire softmax, 80 epoques.

Usage : python router.py --model artifacts/mlp_seed0.bin
"""
from __future__ import annotations

import argparse
import hashlib
import re
import unicodedata
from pathlib import Path

import numpy as np

import mlp_byte

LABELS = ["batterie", "météo", "heure", "calcul", "recherche", "abstention"]
PHRASES = [
    ["batterie", "niveau de charge", "énergie restante", "autonomie"],
    ["météo", "prévisions", "pluie", "temps dehors"],
    ["heure", "horloge", "heure locale", "heure actuelle"],
    ["calcul", "addition", "somme", "multiplie"],
    ["recherche", "cherche sur Wikipédia", "trouve une définition", "encyclopédie"],
    ["bonjour", "merci", "raconte une histoire", "aucune action"],
]
TEST = [
    ["combien de batterie reste-t-il", "quelle autonomie me reste", "es-tu chargé", "énergie disponible"],
    ["va-t-il pleuvoir", "quel temps fera-t-il", "bulletin météo", "prévisions pour demain"],
    ["quelle heure est-il", "lis ton horloge", "il est quelle heure", "donne le temps local"],
    ["calcule 3 plus 8", "additionne 7 et 5", "combien font 2 fois 6", "multiplie 4 par 9"],
    ["recherche les abeilles", "consulte Wikipédia pour Lyon", "cherche le jasmin", "définition de volcan"],
    ["salut toi", "bonne nuit", "ouvre la porte", "joue de la musique"],
]
PREFIXES = ["", "affiche", "donne moi", "je veux", "dis moi"]


def build_dataset():
    trainset = [(p + " " + s, j) for j, row in enumerate(PHRASES)
                for s in row for p in PREFIXES]
    trainset = [(s.strip(), j) for s, j in trainset]
    testset = [(s, j) for j, row in enumerate(TEST) for s in row]
    assert not {norm(x) for x, _ in testset} & {norm(x) for x, _ in trainset}
    assert len(trainset) == 120 and len(testset) == 24
    return trainset, testset


def norm(s: str) -> str:
    return " ".join(re.findall("[a-z0-9]+", unicodedata.normalize("NFD", s.lower())
                              .encode("ascii", "ignore").decode()))


def features(s: str) -> np.ndarray:
    s = " " + norm(s) + " "
    x = np.zeros(512)
    for k in (3, 4):
        for i in range(len(s) - k + 1):
            h = int.from_bytes(hashlib.blake2s(s[i:i + k].encode(), digest_size=2).digest(), "little")
            x[h % 512] += 1
    return x / max(1, np.linalg.norm(x))


def language(s: str, P) -> np.ndarray:
    E, W, V = P
    ctx = list(s.encode("utf-8")[-8:].rjust(8))
    return np.tanh(E[ctx].ravel() @ W) / 8


def lexical(s: str) -> np.ndarray:
    words = norm(s).split()
    return features(words[-1] if words else "")


def train_linear(x: np.ndarray, y: np.ndarray, classes: int = 6, epochs: int = 80) -> np.ndarray:
    w = np.zeros((x.shape[1], classes))
    onehot = np.eye(classes)[y]
    for _ in range(epochs):
        z = x @ w
        z = z - z.max(axis=1, keepdims=True)
        p = np.exp(z)
        p /= p.sum(axis=1, keepdims=True)
        w += 2 * x.T @ (onehot - p) / len(x)
    return w


class Router:
    def __init__(self, P, heads=("char", "language", "lexical")):
        self.P = P
        self.heads = tuple(heads)
        self.w = None

    def vector(self, s: str) -> np.ndarray:
        parts = []
        for h in self.heads:
            if h == "char":
                parts.append(features(s))
            elif h == "language":
                parts.append(language(s, self.P))
            elif h == "lexical":
                parts.append(lexical(s))
            else:
                raise ValueError(h)
        return np.concatenate(parts)

    def fit(self, rows, epochs: int = 80):
        x = np.array([self.vector(s) for s, _ in rows])
        y = np.array([j for _, j in rows])
        self.w = train_linear(x, y, len(LABELS), epochs)
        return self

    def route(self, s: str) -> int:
        return int((self.vector(s) @ self.w).argmax())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", type=Path, default=Path("artifacts/mlp_seed0.bin"))
    ap.add_argument("--full", action="store_true", help="entraine le MLP 5 epoques")
    args = ap.parse_args()

    trainset, testset = build_dataset()
    if args.model.is_file():
        P = mlp_byte.load(args.model, 8)
        src = str(args.model)
    elif args.full:
        stories, _ = __import__("corpus").load_stories()
        a, _ = __import__("corpus").split(stories)
        d = mlp_byte.pairs(a)
        P = mlp_byte.train(d, seed=0, epochs=5)
        args.model.parent.mkdir(parents=True, exist_ok=True)
        mlp_byte.save(P, args.model, 8)
        src = "entraine 5 epoques"
    else:
        raise SystemExit(f"modele absent : {args.model} (lancer mlp_byte.py ou --full)")
    print("modele", src)

    variants = [("char",), ("language",), ("lexical",), ("char", "language", "lexical")]
    results = {}
    for heads in variants:
        r = Router(P, heads).fit(trainset)
        correct = sum(r.route(s) == j for s, j in testset)
        name = "+".join(heads)
        results[name] = correct
        print(f"{name:24s} {correct}/{len(testset)}")
        if heads == ("char", "language", "lexical"):
            r.w.astype("<f4").tofile(Path("artifacts/router.npy"))
            errors = [(s, LABELS[r.route(s)]) for s, j in testset if r.route(s) != j]
            print("erreurs", errors)
    print("resume", results)


if __name__ == "__main__":
    main()
