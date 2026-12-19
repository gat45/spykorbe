"""MLP par octet (256 -> 12 -> 64 tanh -> 256), 25 600 parametres.

Reprend l'architecture du banc francais d'origine, corrige deux points :
- la quantification Q8/Q4/Q2 est toujours calculee depuis les poids FP32
  d'origine (l'original quantifiait Q4/Q2 a partir des poids deja quantifies) ;
- le modele est serialisable (scalaire + int8) et rechargeable sans dependre
  d'un hash de poids lie a une version de NumPy/BLAS.

Usage : python mlp_byte.py --seed 0 --epochs 5 --out artifacts/mlp_seed0.bin
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from corpus import load_stories, split

SHAPES = [(256, 12), (96, 64), (64, 256)]
PARAM_COUNT = sum(a * b for a, b in SHAPES)  # 25 600
CTX = 8
BITS = 8


def pairs(rows: list[str]) -> np.ndarray:
    """Fenetres de 9 octets : 8 octets de contexte + 1 cible."""
    return np.concatenate([
        np.lib.stride_tricks.sliding_window_view(
            np.frombuffer(t.encode("utf-8"), np.uint8), CTX + 1)
        for t in rows
    ]).astype(np.int64)


def init(seed: int) -> list[np.ndarray]:
    rng = np.random.default_rng(seed)
    return [rng.normal(0, .1, shape).astype(np.float32) for shape in SHAPES]


def forward(P, d: np.ndarray):
    E, W, V = P
    x = E[d[:, :CTX]].reshape(-1, 96)
    h = np.tanh(x @ W)
    z = h @ V
    return x, h, z


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def evaluate(P, d: np.ndarray) -> tuple[float, float]:
    _, _, z = forward(P, d)
    p = softmax(z)
    n = len(d)
    bits = float(-np.log2(np.maximum(p[np.arange(n), d[:, -1]], 1e-30)).mean())
    top1 = float((z.argmax(axis=1) == d[:, -1]).mean())
    return bits, top1


def bigram_baseline(train_d: np.ndarray, test_d: np.ndarray) -> float:
    counts = np.full((256, 256), 0.01)
    np.add.at(counts, (train_d[:, -2], train_d[:, -1]), 1)
    prob = counts / counts.sum(axis=1, keepdims=True)
    return float(-np.log2(prob[test_d[:, -2], test_d[:, -1]]).mean())


def train(train_d: np.ndarray, seed: int = 0, epochs: int = 5,
          batch: int = 256, lr: float = .004, log=None) -> list[np.ndarray]:
    """Entrainement Adam, identique a la reference (init N(0,.1), 5 epoques)."""
    rng = np.random.default_rng(seed)
    P = init(seed)
    E, W, V = P
    M = [np.zeros_like(p) for p in P]
    S = [m.copy() for m in M]
    step = 0
    a = train_d.copy()
    for epoch in range(epochs):
        rng.shuffle(a)
        for j in range(0, len(a), batch):
            d = a[j:j + batch]
            x, h, z = forward(P, d)
            g = softmax(z)
            g[np.arange(len(d)), d[:, -1]] -= 1.0
            g /= len(d)
            dh = (g @ V.T) * (1 - h * h)
            de = np.zeros_like(E)
            np.add.at(de, d[:, :CTX], (dh @ W.T).reshape(-1, CTX, 12))
            step += 1
            for p, m, v, t in zip(P, M, S, [de, x.T @ dh, h.T @ g]):
                m *= .9
                m += .1 * t
                v *= .999
                v += .001 * t * t
                p -= lr * m / (1 - .9 ** step) / (
                    np.sqrt(v / (1 - .999 ** step)) + 1e-8)
        if log is not None:
            log(f"epoch {epoch + 1}/{epochs}")
    return P


def quantize(P, bits: int) -> list[np.ndarray]:
    """Quantification symetrique par tenseur, calcul flottant (comme l'original)."""
    levels = 2 ** (bits - 1) - 1
    out = []
    for src in P:
        scale = float(np.max(np.abs(src))) / levels
        out.append(np.rint(src / scale).astype(np.float32) * np.float32(scale))
    return out


def quantize_block(P, bits: int = 4, block: int = 32) -> list[np.ndarray]:
    """Quantification par bloc (group size) : chaque bloc de `block` valeurs
    a sa propre echelle. Corrige l'effondrement du Q4/Q2 en per-tenseur."""
    levels = 2 ** (bits - 1) - 1
    out = []
    for src in P:
        flat = np.asarray(src).ravel().astype(np.float32)
        n = flat.size
        pad = (-n) % block
        work = np.concatenate([flat, np.zeros(pad, dtype=np.float32)]) if pad else flat.copy()
        work = work.reshape(-1, block)
        scales = np.maximum(np.abs(work).max(axis=1), 1e-12) / levels
        q = np.rint(work / scales[:, None]).clip(-levels, levels).astype(np.float32)
        dq = (q * scales[:, None]).ravel()[:n].reshape(src.shape)
        out.append(dq.astype(np.float32))
    return out


def pack(P, bits: int = 8) -> bytes:
    """Format : pour chaque tenseur, float32 scale + int8 codes (ordre C)."""
    levels = 2 ** (bits - 1) - 1
    dtype = np.int8 if bits == 8 else np.int16
    data = b""
    for src in P:
        scale = float(np.max(np.abs(src))) / levels
        q = np.rint(src / scale).clip(-levels, levels).astype(dtype)
        data += np.array(scale, dtype="<f4").tobytes() + q.tobytes()
    return data


def unpack(data: bytes, bits: int = 8) -> list[np.ndarray]:
    dtype = np.int8 if bits == 8 else np.int16
    itemsize = np.dtype(dtype).itemsize
    arrays = []
    pos = 0
    for shape in SHAPES:
        k = int(np.prod(shape))
        scale = np.frombuffer(data, "<f4", 1, pos)[0]
        q = np.frombuffer(data, dtype, k, pos + 4).reshape(shape)
        arrays.append(q.astype(np.float32) * np.float32(scale))
        pos += 4 + k * itemsize
    if pos != len(data):
        raise ValueError(f"taille inattendue : {len(data)} octets, {pos} consommes")
    return arrays


def save(P, path: Path, bits: int = 8) -> str:
    import hashlib
    blob = pack(P, bits)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(blob)
    return hashlib.sha256(blob).hexdigest()


def load(path: Path, bits: int = 8) -> list[np.ndarray]:
    return unpack(Path(path).read_bytes(), bits)


def train_qat(P, train_d: np.ndarray, bits: int = 4, block: int = 32,
              epochs: int = 2, batch: int = 256, lr: float = 1e-4,
              seed: int = 0, log=None) -> list[np.ndarray]:
    """Quantization-Aware Training (STE) : fine-tune avec quantification
    simulee par bloc dans le forward. Corrige la degradation du Q4/Q2."""
    rng = np.random.default_rng(seed + 7)
    M = [np.zeros_like(p) for p in P]
    S = [m.copy() for m in M]
    step = 0
    a = train_d.copy()
    for epoch in range(epochs):
        rng.shuffle(a)
        for j in range(0, len(a), batch):
            d = a[j:j + batch]
            Q = quantize_block(P, bits, block)
            # forward/grad sur les poids quantifies, mise a jour des poids FP (STE)
            x, h, z = forward(Q, d)
            g = softmax(z)
            g[np.arange(len(d)), d[:, -1]] -= 1.0
            g /= len(d)
            dh = (g @ Q[2].T) * (1 - h * h)
            de = np.zeros_like(P[0])
            np.add.at(de, d[:, :CTX], (dh @ Q[1].T).reshape(-1, CTX, 12))
            step += 1
            grads = [de, x.T @ dh, h.T @ g]
            for p, m, v, t in zip(P, M, S, grads):
                m *= .9
                m += .1 * t
                v *= .999
                v += .001 * t * t
                p -= lr * m / (1 - .9 ** step) / (
                    np.sqrt(v / (1 - .999 ** step)) + 1e-8)
        if log is not None:
            q = evaluate(quantize_block(P, bits, block), a[:1000] if len(a) > 1000 else a)
            log(f"qat epoch {epoch + 1}/{epochs} q{bits} b/o={q[0]:.4f}")
    return P


def greedy(P, context: bytes, steps: int = 48) -> bytes:
    """Generation gloutonne d'octets a partir d'un contexte."""
    E, W, V = P
    buf = bytearray(context[-CTX:].rjust(CTX, b" "))
    for _ in range(steps):
        ctx = np.frombuffer(bytes(buf[-CTX:]), np.uint8)
        x = E[ctx].reshape(1, 96)
        z = np.tanh(x @ W) @ V
        buf.append(int(z.argmax()))
    return bytes(buf)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--quick", action="store_true", help="1 epoque, sert aux tests")
    args = ap.parse_args()
    stories, digest = load_stories()
    train_s, test_s = split(stories)
    a, b = pairs(train_s), pairs(test_s)
    epochs = 1 if args.quick else args.epochs
    print(f"corpus sha256={digest} train={a.shape} test={b.shape}")
    print(f"bigram {bigram_baseline(a, b):.9f} bits/octet")
    P = train(a, seed=args.seed, epochs=epochs)
    fp = evaluate(P, b)
    print(f"seed {args.seed} fp32 bits/octet={fp[0]:.9f} top1={fp[1]:.6f}")
    for bits in (8, 4, 2):
        Q = quantize(P, bits)
        ev = evaluate(Q, b)
        print(f"seed {args.seed} q{bits} bits/octet={ev[0]:.9f} top1={ev[1]:.6f}")
    out = args.out or Path("artifacts") / f"mlp_seed{args.seed}.bin"
    sha = save(P, out, 8)
    reloaded = load(out, 8)
    ev = evaluate(reloaded, b)
    print(f"saved {out} sha256={sha} reload_bits={ev[0]:.9f} reload_top1={ev[1]:.6f}")

    # Echantillon de generation (demonstratif, pas une evaluation de dialogue).
    sample = greedy(P, "Le petit chat".encode("utf-8"), 64)
    print("sample", json.dumps(sample.decode("utf-8", errors="replace")))


if __name__ == "__main__":
    main()
