"""Memoire temporelle d'intention : RNN tanh vs SNN LIF, 1 446 parametres.

Tache : parmi 5 intentions (0..4), une annulation/inconnue (5) et des tours
neutres (6), retenir la derniere intention non neutre. 7 entrees, 32 cellules,
6 sorties. Aucun texte libre : uniquement des codes d'intention.

Entrainement : Adam 900 pas, 3 graines, validation selectionnant les poids.
Comparaison : regle exacte, tanh, SNN LIF, et entrainement mixte 8+16 tours.

Usage : python temporal.py --steps 900 --out artifacts/temporal.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent


def make(seed: int, n: int = 1200, t: int = 8):
    r = np.random.default_rng(seed)
    x = np.full((t, n), 6, dtype=np.int32)
    y = np.arange(n) % 6
    r.shuffle(y)
    for i, k in enumerate(y):
        last = r.integers(t)
        x[:last, i] = r.choice(7, last, p=[.09, .09, .09, .09, .09, .15, .4])
        x[last, i] = k
        if k == 5 and i % 4 == 0:
            x[:, i] = 6
    return x, y


def rule(x):
    s = np.full(x.shape[1], 5)
    for u in x:
        s = np.where(u == 6, s, u)
    return s


def init(seed: int):
    r = np.random.default_rng(seed)
    return [r.normal(0, s, shape).astype("f") for shape, s in
            [((7, 32), .47), ((32, 32), .13), ((32, 6), .15), ((6,), 0)]]


def param_count(P) -> int:
    return sum(int(p.size) for p in P)


def forward(P, seq, mode: str):
    w, r, v, b = P
    h = np.zeros((seq.shape[1], 32), "f")
    u = h.copy()
    states = []
    for z in seq:
        a = w[z] + h @ r
        if mode == "snn":
            a = a + .82 * u
            new = (a >= .65).astype("f")
            u = a - .65 * new
        else:
            new = np.tanh(a)
        states.append((h, a, new))
        h = new
    return h @ v + b, states


def predict(P, x, mode: str):
    return forward(P, x, mode)[0].argmax(1)


def score(pred, y):
    """[justes, faux departs (predit 5 sur vrai non-5), omissions (predit non-5 sur vrai 5)]"""
    return [int((pred == y).sum()), int(((pred != 5) & (y == 5)).sum()),
            int(((pred == 5) & (y != 5)).sum())]


def train(seed, mode, steps=900, mixed=False, n_val=1200):
    P = init(seed)
    rng = np.random.default_rng(seed + 333)
    seq, y = make(101, 6000)
    val, target = make(102, n_val)
    m = [p * 0 for p in P]
    s = [p * 0 for p in P]
    if mixed:
        long_train, long_y = make(301, 6000, 16)
        long_val, long_target = make(302, n_val, 16)
    best = -1
    epoch = 0
    chosen = [p.copy() for p in P]
    for step in range(1, steps + 1):
        ids = rng.integers(len(y), size=96)
        data, truth = (long_train, long_y) if mixed and step % 2 == 0 else (seq, y)
        batch = data[:, ids]
        o, states = forward(P, batch, mode)
        g = np.exp(o - o.max(1, keepdims=True))
        g /= g.sum(1, keepdims=True)
        g[np.arange(len(ids)), truth[ids]] -= 1
        g /= len(ids)
        dw, dr = [p * 0 for p in P[:2]]
        dv = states[-1][2].T @ g
        dh = g @ P[2].T
        du = np.zeros_like(dh)
        for z, (h, a, new) in reversed(list(zip(batch, states))):
            if mode == "snn":
                surrogate = 1 / (1 + 2 * np.abs(a - .65)) ** 2
                da = du + (dh - .65 * du) * surrogate
                du = .82 * da
            else:
                da = dh * (1 - new * new)
            dh = da @ P[1].T
            dr += h.T @ da
            np.add.at(dw, z, da)
        for j, grad in enumerate([dw, dr, dv, g.sum(0)]):
            grad = np.clip(grad, -1, 1)
            m[j] = .9 * m[j] + .1 * grad
            s[j] = .999 * s[j] + .001 * grad ** 2
            P[j] -= .006 * m[j] / (1 - .9 ** step) / (np.sqrt(s[j] / (1 - .999 ** step)) + 1e-8)
        if step % 100 == 0:
            accuracy = int((predict(P, val, mode) == target).sum())
            if mixed:
                accuracy += int((predict(P, long_val, mode) == long_target).sum())
            if accuracy > best:
                best = accuracy
                epoch = step
                chosen = [p.copy() for p in P]
    return chosen, epoch, best


def pack(P):
    result = []
    for a in P:
        scale = float(np.max(np.abs(a)) / 127) or 1
        result.append([scale, np.rint(a / scale).clip(-127, 127).astype("i1").tolist()])
    return result


def unpack(record):
    return [np.array(q, dtype="f") * np.float32(scale) for scale, q in record]


def unique(t: int, n: int = 1200, seed_base: int = 500):
    exclude = set()
    for seed, count, length in [(101, 6000, 8), (102, 1200, 8), (301, 6000, 16),
                                (302, 1200, 16), (208, 1200, 8), (216, 1200, 16)]:
        if length == t:
            exclude.update(map(tuple, make(seed, count, t)[0].T))
    chosen = []
    for seed in range(seed_base + t, seed_base + 200 + t):
        rows, labels = make(seed, 2400, t)
        for x, y in zip(rows.T, labels):
            if y != len(chosen) % 6 or tuple(x) in exclude:
                continue
            exclude.add(tuple(x))
            chosen.append(x)
            if len(chosen) == n:
                a = np.stack(chosen).T
                assert np.array_equal(rule(a), np.arange(n) % 6)
                return a, rule(a)
    raise RuntimeError("pas assez de sequences distinctes")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=900)
    ap.add_argument("--out", type=Path, default=Path("artifacts/temporal.json"))
    ap.add_argument("--quick", action="store_true", help="200 pas, eval 120 sequences")
    args = ap.parse_args()
    steps = 200 if args.quick else args.steps
    n_eval = 120 if args.quick else 1200
    n_val = 300 if args.quick else 1200
    print("parametres", param_count(init(0)))
    selected = {}
    summary = {}
    for mode in ("snn", "tanh"):
        trials = []
        for seed in range(3):
            p, epoch, best = train(seed, mode, steps=steps, n_val=n_val)
            print(mode, seed, "etape", epoch, "validation", best)
            trials.append((best, seed, pack(p)))
        best, seed, data = max(trials, key=lambda item: item[0])
        selected[mode] = dict(seed=seed, validation=best, weights=data)
        print("retenu", mode, seed)
    for mixed in (False, True):
        tag = "mixte" if mixed else "simple"
        for mode in ("snn", "tanh"):
            p, epoch, best = train(0, mode, steps=steps, mixed=mixed, n_val=n_val)
            q = unpack(pack(p))
            row = {}
            for t in (8, 16):
                x, y = make(200 + t, n_eval, t)
                row[t] = {"fp32": score(predict(p, x, mode), y),
                          "q8": score(predict(q, x, mode), y)}
            summary[f"{mode}_{tag}"] = row
            print(mode, tag, "val", best, {k: v["fp32"] for k, v in row.items()})
    print("regle", {t: score(rule(x), y) for t, (x, y) in
                    ((t, make(200 + t, n_eval, t)) for t in (8, 16))})
    out = args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"selected": selected, "summary": summary},
                              separators=(",", ":")), encoding="utf-8")
    print("saved", out)


if __name__ == "__main__":
    main()
