"""Entrainement ORBE V3 sur corpus de culture francaise."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

import bpe
import corpus_culture as cc
import orbe_v3 as ov3
import orbe_v3_train as t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--vocab", type=int, default=256)
    ap.add_argument("--T", type=int, default=16)
    ap.add_argument("--d", type=int, default=32)
    ap.add_argument("--layers", type=int, default=2)
    ap.add_argument("--heads", type=int, default=2)
    ap.add_argument("--expert", type=int, default=16)
    ap.add_argument("--rank", type=int, default=4)
    ap.add_argument("--experts", type=int, default=4)
    ap.add_argument("--ple", type=int, default=8)
    ap.add_argument("--engram", type=int, default=8)
    ap.add_argument("--engram-size", type=int, default=256)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=Path("artifacts/orbe_v3_culture.npz"))
    args = ap.parse_args()

    texts = cc.load_culture_texts()
    print(f"Culture texts: {len(texts)}, chars: {sum(len(t) for t in texts)}")
    tok = bpe.train_bpe(texts, vocab_size=args.vocab)
    bpe.save(tok, Path("artifacts") / f"bpe_culture_{args.vocab}.json")
    stream = np.asarray([], np.int64)
    ids = []
    for txt in texts:
        ids.extend(bpe.encode(txt, tok)); ids.extend(bpe.encode("\n\n", tok))
    stream = np.asarray(ids, np.int64)
    # split 90/10
    n = int(len(stream) * 0.9)
    train_stream = stream[:n]
    test_stream = stream[n:]

    T = args.T
    d = args.d
    L = args.layers
    H = args.heads
    Fe = args.expert
    r = args.rank
    E = args.experts
    ple = args.ple
    ed = args.engram
    es = args.engram_size
    V = tok["vocab_size"]
    chunks = ov3.make_chunks(train_stream, T)
    test_chunks = ov3.make_chunks(test_stream, T)
    print(f"vocab={V} train_tokens={len(train_stream)} chunks={len(chunks)} test_tokens={len(test_stream)}")
    P = ov3.init_params(V, T, d, L, H, Fe, r, E, ple, ed, es, seed=args.seed)
    M = {}
    Vv = {}
    for k in P:
        if isinstance(P[k], list):
            for l in range(L):
                for e in range(E):
                    for kk in ["base", "delta_a", "delta_b", "bias"]:
                        M[f"experts_{l}_{e}_{kk}"] = np.zeros_like(P[f"experts_{l}"][e][kk])
                        Vv[f"experts_{l}_{e}_{kk}"] = np.zeros_like(P[f"experts_{l}"][e][kk])
        else:
            if np.issubdtype(P[k].dtype, np.floating):
                M[k] = np.zeros_like(P[k])
                Vv[k] = np.zeros_like(P[k])
    epochs = args.epochs
    for epoch in range(epochs):
        rng = np.random.default_rng(args.seed + epoch)
        order = rng.permutation(len(chunks))
        losses = []
        for start in range(0, len(order), 8):
            idx = order[start:start + 8]
            xb = chunks[idx, :-1]
            yb = chunks[idx, 1:]
            snn_b = np.zeros((xb.shape[0], xb.shape[1], 4), np.float32)
            for c in range(4):
                snn_b[:, :, c] = ((xb >> c) & 1).astype(np.float32)
            loss = t.train_step(P, xb, yb, snn_b, T, d, L, H, Fe, r, E, ple, ed, es, 1e-3, M, Vv, start, dropout=0.0, rng=None, wd=0.0)
            losses.append(loss)
            if (start // 8) % 20 == 0:
                print(f"  step {start//8} loss={loss:.4f}", flush=True)
        snn_t = np.zeros((test_chunks.shape[0], T, 4), np.float32)
        for c in range(4):
            snn_t[:, :, c] = ((test_chunks[:, :-1] >> c) & 1).astype(np.float32)
        val_bpt = ov3.bits_per_token(P, test_chunks[:, :-1], test_chunks[:, 1:], snn_t, T, d, L, H, Fe, r, E, ple, ed, es)
        print(f"epoch {epoch+1}/{epochs} mean_loss={np.mean(losses):.4f} val_bpt={val_bpt:.4f}", flush=True)
    snn_test = np.zeros((test_chunks.shape[0], T, 4), np.float32)
    for c in range(4):
        snn_test[:, :, c] = ((test_chunks[:, :-1] >> c) & 1).astype(np.float32)
    bpt = ov3.bits_per_token(P, test_chunks[:, :-1], test_chunks[:, 1:], snn_test, T, d, L, H, Fe, r, E, ple, ed, es)
    acc = ov3.accuracy(P, test_chunks[:, :-1], test_chunks[:, 1:], snn_test, T, d, L, H, Fe, r, E, ple, ed, es)
    print(f"trained culture test bpt={bpt:.4f} acc={acc:.4f}")
    arrays = {}
    for k, v in P.items():
        if isinstance(v, list):
            for l in range(L):
                for e, exp in enumerate(v[l] if isinstance(v[l], list) else [v[l]]):
                    for kk, vv in (exp.items() if isinstance(exp, dict) else []):
                        arrays[f"{k}_{l}_{e}_{kk}"] = vv
        else:
            arrays[k] = v
    arrays["meta"] = np.array(json.dumps({"T": T, "d": d, "L": L, "H": H, "Fe": Fe, "r": r, "E": E, "V": V, "ple": ple, "engram_dim": ed, "engram_size": es}))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.out, **arrays)
    (args.out.with_suffix(".tokenizer.json")).write_text(json.dumps(tok, separators=(",", ":")), encoding="utf-8")
    print("saved", args.out, args.out.stat().st_size)


if __name__ == "__main__":
    main()
