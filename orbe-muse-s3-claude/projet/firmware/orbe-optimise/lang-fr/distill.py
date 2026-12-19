"""Distillation : Transformer (teacher) -> GRU (student).

Optimisation du modele de langage : reduire la taille tout en gardant la
qualite (soft targets + temperature). Suit JEPA_FUSION_PLAN.md section 3.A.1.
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
import gru_token as gru
import transformer as tr


def teacher_logits(TP, Ttok, Tcfg, x):
    # x: (B,T) ids -> logits (B,T,Vt)
    V, Tctx, d, L, H, F = Tcfg
    return tr.forward(TP, x, Tctx, d, L, H, F)


def kd_loss(student_logits, teacher_logits, targets, T_temp=4.0, alpha=0.5):
    # soft CE + hard CE
    V = student_logits.shape[-1]
    # soft
    t_soft = teacher_logits / T_temp
    s_soft = student_logits / T_temp
    # log softmax student
    mx = s_soft.max(axis=-1, keepdims=True)
    logp_s = s_soft - mx - np.log(np.exp(s_soft - mx).sum(axis=-1, keepdims=True))
    # teacher probs
    mx_t = t_soft.max(axis=-1, keepdims=True)
    p_t = np.exp(t_soft - mx_t)
    p_t = p_t / p_t.sum(axis=-1, keepdims=True)
    # soft loss mean over tokens
    soft = -np.sum(p_t * logp_s, axis=-1).mean()
    # hard CE
    flat = student_logits.reshape(-1, V)
    mxh = flat.max(axis=1, keepdims=True)
    logph = flat - mxh - np.log(np.exp(flat - mxh).sum(axis=1, keepdims=True))
    yf = targets.reshape(-1)
    hard = -logph[np.arange(len(yf)), yf].mean()
    return alpha * (T_temp ** 2) * soft + (1 - alpha) * hard


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--teacher", type=Path, default=Path("artifacts/transformer.npz"))
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("artifacts/gru_distilled.npz"))
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()

    # teacher config
    TP, ttok, tmeta = tr.load_npz(args.teacher)
    Tcfg = (tmeta["V"], tmeta["T"], tmeta["d"], tmeta["L"], tmeta["H"], tmeta["F"])
    Vt = tmeta["V"]

    # corpus (TinyStories 90/10)
    stories, _ = corpus.load_stories()
    train_s, test_s = corpus.split(stories)
    # BPE aligned with teacher (1024) if possible else 512
    tok = bpe.load(Path("artifacts/bpe_1024_full.json")) if Path("artifacts/bpe_1024_full.json").is_file() else bpe.train_bpe(train_s, 512)
    if tok["vocab_size"] != Vt:
        # rebuild with teacher vocab size
        tok = bpe.train_bpe(train_s, vocab_size=Vt)
        bpe.save(tok, Path("artifacts/bpe_distill.json"))
    stream = gru.token_stream(tok, train_s)
    test_stream = gru.token_stream(tok, test_s)
    SEQ = 16
    chunks = gru.make_chunks(stream, seq=SEQ)
    test_chunks = gru.make_chunks(test_stream, seq=SEQ)
    Vs = tok["vocab_size"]
    # student smaller
    SP = gru.init_params(Vs, emb=16, hid=48, seed=0)
    # align vocab sizes: teacher Vt may differ from student Vs; if mismatch, skip soft (hard only)
    use_kd = (Vs == Vt)
    print(f"teacher vocab {Vt} student vocab {Vs} kd={use_kd} params={gru.param_count(SP)}")

    # training with KD
    rng = np.random.default_rng(0)
    names = [k for k in gru.PARAM_NAMES if k in SP]
    M = {k: np.zeros_like(SP[k]) for k in names}
    Vv = {k: np.zeros_like(SP[k]) for k in names}
    step = 0
    epochs = 1 if args.quick else args.epochs
    for epoch in range(epochs):
        order = rng.permutation(len(chunks))
        for start in range(0, len(order), 32):
            idx = order[start:start + 32]
            c = chunks[idx]
            x = c[:, :-1]; y = c[:, 1:]
            # teacher logits
            if use_kd:
                tl = teacher_logits(TP, ttok, Tcfg, x.astype(np.int64))
                # map teacher vocab -> student vocab if same size; else use hard only
            # student forward
            sl, cache = gru.forward(SP, x, want_cache=True)
            # gradient via gru.loss_and_grad (hard) + KD adjustment on output layer
            loss, grads = gru.loss_and_grad(SP, x, y)
            if use_kd:
                # add soft gradient to Wo, bo
                # compute soft loss gradient wrt sl
                T_temp = 4.0
                t_soft = tl / T_temp
                s_soft = sl / T_temp
                mx = s_soft.max(axis=-1, keepdims=True)
                # softmax student
                ex = np.exp(s_soft - mx)
                ps = ex / ex.sum(axis=-1, keepdims=True)
                # teacher probs
                mxt = t_soft.max(axis=-1, keepdims=True)
                pt = np.exp(t_soft - mxt)
                pt = pt / pt.sum(axis=-1, keepdims=True)
                # d soft loss wrt sl = (ps - pt)/T_temp  (times T^2 handled in scale)
                dsoft = (ps - pt) / T_temp  # (B,T,V)
                # gradient Wo: hs.T @ dsoft * (T^2 alpha) ; hs from cache
                hs = np.stack([(1 - cc[2]) * cc[1] + cc[2] * cc[5] for cc in cache], axis=1)
                alpha = 0.5
                grads["Wo"] = grads["Wo"] + alpha * (T_temp ** 2) * (hs.reshape(-1, hs.shape[-1]).T @ dsoft.reshape(-1, Vs)) / len(y.flatten())
                grads["bo"] = grads["bo"] + alpha * (T_temp ** 2) * dsoft.reshape(-1, Vs).sum(axis=0) / len(y.flatten())
            # clip
            norm = math.sqrt(sum(float((g * g).sum()) for g in grads.values()))
            sc = 1.0 if norm <= 5.0 else 5.0 / norm
            step += 1
            for k in names:
                g = grads[k] * sc
                M[k] = 0.9 * M[k] + 0.1 * g
                Vv[k] = 0.999 * Vv[k] + 0.001 * g * g
                SP[k] -= 3e-3 * (M[k] / (1 - 0.9 ** step)) / (np.sqrt(Vv[k] / (1 - 0.999 ** step)) + 1e-8)
        print(f"epoch {epoch+1}/{epochs} done", flush=True)

    # eval
    fp_te = gru.bits_per_token(SP, test_chunks)
    acc = gru.accuracy(SP, test_chunks)
    print(f"distilled student test bpt={fp_te:.5f} acc={acc:.4f} params={gru.param_count(SP)}")
    gru.save_npz(SP, tok, args.out)
    print("saved", args.out, args.out.stat().st_size)


if __name__ == "__main__":
    main()
