"""Encodeur JEPA compact pour le francais (T-JEPA style).

Predire des significations dans l'espace latent, pas des tokens.
Inspire de Pioupiou JEPA, Pantagruel, T-JEPA.

Usage : python jepa_encoder.py --epochs 2 --out artifacts/jepa_encoder.npz
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

import bpe
import corpus
import corpus_full as cf


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def layernorm(x, g, b, eps=1e-5):
    mean = x.mean(axis=-1, keepdims=True)
    var = ((x - mean) ** 2).mean(axis=-1, keepdims=True)
    inv = 1.0 / np.sqrt(var + eps)
    xhat = (x - mean) * inv
    return xhat * g + b, xhat, inv


def init_params(V, T, d=64, L=2, H=4, seed=0, ema_decay=0.996):
    rng = np.random.default_rng(seed)
    sc = 1.0 / math.sqrt(d)
    P = {
        "wte": rng.normal(0, 0.08, (V, d)).astype(np.float32),
        "wpe": rng.normal(0, 0.08, (T, d)).astype(np.float32),
        "ema_decay": np.array(ema_decay, dtype=np.float32),
    }
    for l in range(L):
        P[f"ln1g_{l}"] = np.ones(d, np.float32)
        P[f"ln1b_{l}"] = np.zeros(d, np.float32)
        P[f"Wq_{l}"] = rng.normal(0, sc, (d, d)).astype(np.float32)
        P[f"Wk_{l}"] = rng.normal(0, sc, (d, d)).astype(np.float32)
        P[f"Wv_{l}"] = rng.normal(0, sc, (d, d)).astype(np.float32)
        P[f"Wo_{l}"] = rng.normal(0, sc, (d, d)).astype(np.float32)
        P[f"ln2g_{l}"] = np.ones(d, np.float32)
        P[f"ln2b_{l}"] = np.zeros(d, np.float32)
        P[f"W1_{l}"] = rng.normal(0, sc, (d, 4 * d)).astype(np.float32)
        P[f"b1_{l}"] = np.zeros(4 * d, np.float32)
        P[f"W2_{l}"] = rng.normal(0, sc, (4 * d, d)).astype(np.float32)
        P[f"b2_{l}"] = np.zeros(d, np.float32)
    P["lnfg"] = np.ones(d, np.float32)
    P["lnfb"] = np.zeros(d, np.float32)
    return P


def encode(P, ids, T, d, L, H):
    """Encode tokens to latent (B, T, d)."""
    B, Tn = ids.shape
    hd = d // H
    x = P["wte"][ids] + P["wpe"][np.arange(Tn)]
    for l in range(L):
        xhat1, _, _ = layernorm(x, P[f"ln1g_{l}"], P[f"ln1b_{l}"])
        Q = xhat1 @ P[f"Wq_{l}"]
        K = xhat1 @ P[f"Wk_{l}"]
        Vv = xhat1 @ P[f"Wv_{l}"]
        Qh = Q.reshape(B, Tn, H, hd).transpose(0, 2, 1, 3)
        Kh = K.reshape(B, Tn, H, hd).transpose(0, 2, 1, 3)
        Vh = Vv.reshape(B, Tn, H, hd).transpose(0, 2, 1, 3)
        scores = (Qh @ Kh.transpose(0, 1, 3, 2)) / math.sqrt(hd)
        mask = np.triu(np.ones((Tn, Tn), dtype=bool), k=1)
        scores = np.where(mask[None, None, :, :], -1e9, scores)
        mx = scores.max(axis=-1, keepdims=True)
        ex = np.exp(scores - mx)
        probs = ex / ex.sum(axis=-1, keepdims=True)
        attnh = probs @ Vh
        attn = attnh.transpose(0, 2, 1, 3).reshape(B, Tn, d)
        attn_out = attn @ P[f"Wo_{l}"]
        x1 = x + attn_out
        xhat2, _, _ = layernorm(x1, P[f"ln2g_{l}"], P[f"ln2b_{l}"])
        a = xhat2 @ P[f"W1_{l}"] + P[f"b1_{l}"]
        r = np.where(a > 0, a, 0.0).astype(np.float32)
        y = r @ P[f"W2_{l}"] + P[f"b2_{l}"]
        x = x1 + y
    xf, _, _ = layernorm(x, P["lnfg"], P["lnfb"])
    return xf


def jepa_loss(P, ids, mask_ratio=0.3, T=32, d=64, L=2, H=4, seed=0):
    """JEPA loss: mask some tokens, predict their latent from context."""
    rng = np.random.default_rng(seed)
    B, Tn = ids.shape
    # create mask
    mask = rng.random((B, Tn)) < mask_ratio
    # context: masked tokens replaced by a special token (0 = padding)
    ctx_ids = ids.copy()
    ctx_ids[mask] = 0  # mask token
    # encode context (student)
    ctx_latent = encode(P, ctx_ids, Tn, d, L, H)  # (B, T, d)
    # target: encode full (teacher, EMA — here just no-grad copy)
    with np.errstate(all='ignore'):
        tgt_latent = encode(P, ids, Tn, d, L, H)  # (B, T, d)
    # predict masked positions
    # simple: MSE between predicted and target at masked positions
    if not mask.any():
        return 0.0
    pred = ctx_latent[mask]
    tgt = tgt_latent[mask]
    # L2 loss in latent space
    loss = float(np.mean((pred - tgt) ** 2))
    return loss


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--vocab", type=int, default=256)
    ap.add_argument("--T", type=int, default=32)
    ap.add_argument("--d", type=int, default=64)
    ap.add_argument("--layers", type=int, default=2)
    ap.add_argument("--heads", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=Path("artifacts/jepa_encoder.npz"))
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()

    stories, digest = cf.load_full()
    train_s, test_s = cf.split_full(stories)
    train_s = train_s[:50]
    test_s = test_s[:10]
    tok = bpe.train_bpe(train_s, vocab_size=args.vocab)
    bpe.save(tok, Path("artifacts") / f"bpe_jepa_{args.vocab}.json")
    stream = np.asarray([], np.int64)
    ids = []
    for t in train_s:
        ids.extend(bpe.encode(t, tok)); ids.extend(bpe.encode("\n\n", tok))
    stream = np.asarray(ids, np.int64)

    T = args.T
    d = args.d
    L = args.layers
    H = args.heads
    V = tok["vocab_size"]
    # make chunks
    usable = (len(stream) - 1) // T * T
    body = stream[:usable + 1]
    view = np.lib.stride_tricks.sliding_window_view(body, T + 1)[::T]
    chunks = view.astype(np.int64)
    print(f"corpus sha256={digest} vocab={V} train_tokens={len(stream)} chunks={len(chunks)}")
    P = init_params(V, T, d, L, H, seed=args.seed)
    pc = sum(int(v.size) for v in P.values() if isinstance(v, np.ndarray))
    print(f"parametres {pc}  T={T} d={d} L={L} H={H}")
    epochs = 1 if args.quick else args.epochs
    for epoch in range(epochs):
        rng = np.random.default_rng(args.seed + epoch)
        losses = []
        for start in range(0, len(chunks), 16):
            idx = rng.permutation(len(chunks))[:16]
            xb = chunks[idx, :-1]
            loss = jepa_loss(P, xb, mask_ratio=0.3, T=T, d=d, L=L, H=H, seed=args.seed + epoch + start)
            losses.append(loss)
            if start % 160 == 0:
                print(f"  step {start//16} loss={loss:.4f}", flush=True)
        print(f"epoch {epoch+1}/{epochs} mean_loss={np.mean(losses):.4f}", flush=True)
    # Save
    arrays = {k: v for k, v in P.items() if isinstance(v, np.ndarray)}
    arrays["meta"] = np.array(json.dumps({"T": T, "d": d, "L": L, "H": H, "V": V}))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.out, **arrays)
    (args.out.with_suffix(".tokenizer.json")).write_text(json.dumps(tok, separators=(",", ":")), encoding="utf-8")
    print("saved", args.out, args.out.stat().st_size)
    # Test encode
    test_ids = np.array([bpe.encode("Le petit chat", tok)[:T]], dtype=np.int64)
    if test_ids.shape[1] < T:
        test_ids = np.pad(test_ids, ((0, 0), (0, T - test_ids.shape[1])), constant_values=0)
    latent = encode(P, test_ids, T, d, L, H)
    print(f"latent shape: {latent.shape}, mean: {latent.mean():.4f}, std: {latent.std():.4f}")


if __name__ == "__main__":
    main()
