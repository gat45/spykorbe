"""Entrainement conjoint : GRU avec poids lies (Wo = E^T).

Demonstration de l'optimisation conjointe (JOINT_WEIGHTS_PLAN.md 1.1).
Compare GRU lie vs non lie sur TinyStories 90/10.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

import bpe
import corpus
import gru_token as gru


def init_tied(vocab, emb=16, hid=48, seed=0):
    rng = np.random.default_rng(seed)
    s = 1.0 / math.sqrt(hid)
    P = {
        "E": rng.normal(0, .1, (vocab, emb)).astype(np.float32),
        "Wz": rng.normal(0, .1, (emb, hid)).astype(np.float32),
        "Uz": rng.normal(0, s, (hid, hid)).astype(np.float32),
        "bz": np.zeros(hid, np.float32),
        "Wr": rng.normal(0, .1, (emb, hid)).astype(np.float32),
        "Ur": rng.normal(0, s, (hid, hid)).astype(np.float32),
        "br": np.zeros(hid, np.float32),
        "Wn": rng.normal(0, .1, (emb, hid)).astype(np.float32),
        "Un": rng.normal(0, s, (hid, hid)).astype(np.float32),
        "bn": np.zeros(hid, np.float32),
        "bo": np.zeros(vocab, np.float32),
    }
    return P


def forward_tied(P, x_ids):
    B, T = x_ids.shape
    H = P["Uz"].shape[0]
    V = P["E"].shape[0]
    h = np.zeros((B, H), np.float32)
    xs = P["E"][x_ids]
    hs = np.empty((B, T, H), np.float32)
    for t in range(T):
        x = xs[:, t]
        z = gru.sigmoid(x @ P["Wz"] + h @ P["Uz"] + P["bz"])
        r = gru.sigmoid(x @ P["Wr"] + h @ P["Ur"] + P["br"])
        n = np.tanh(x @ P["Wn"] + (r * h) @ P["Un"] + P["bn"])
        h = (1 - z) * h + z * n
        hs[:, t] = h
    # logits = hs @ E.T + bo  (tied)
    logits = hs @ P["E"].T + P["bo"]
    return logits


def loss_and_grad_tied(P, x_ids, y_ids):
    B, T = x_ids.shape
    H = P["Uz"].shape[0]
    V = P["E"].shape[0]
    # forward with cache
    h = np.zeros((B, H), np.float32)
    xs = P["E"][x_ids]
    hs = np.empty((B, T, H), np.float32)
    caches = []
    for t in range(T):
        x = xs[:, t]
        z = gru.sigmoid(x @ P["Wz"] + h @ P["Uz"] + P["bz"])
        r = gru.sigmoid(x @ P["Wr"] + h @ P["Ur"] + P["br"])
        rh = r * h
        n = np.tanh(x @ P["Wn"] + rh @ P["Un"] + P["bn"])
        h_new = (1 - z) * h + z * n
        caches.append((x, h, z, r, rh, n))
        h = h_new
        hs[:, t] = h
    logits = hs @ P["E"].T + P["bo"]
    flat = logits.reshape(-1, V)
    mx = flat.max(axis=1, keepdims=True)
    ex = np.exp(flat - mx)
    prob = ex / ex.sum(axis=1, keepdims=True)
    yf = y_ids.reshape(-1)
    ntok = len(yf)
    loss = float(-np.log(np.maximum(prob[np.arange(ntok), yf], 1e-30)).mean())
    dlogits = prob.copy()
    dlogits[np.arange(ntok), yf] -= 1.0
    dlogits /= ntok
    dlogits = dlogits.reshape(B, T, V)
    grads = {k: np.zeros_like(v) for k, v in P.items()}
    # dL/dE from output: hs.T @ dlogits -> (H,V) then transpose to (V,H)? E is (V,emb). logits=hs@E.T -> dE = dlogits.T @ hs  (V? no)
    # logits (B,T,V) = hs (B,T,H) @ E.T (H,V)? E is (V,emb), E.T is (emb,V). hs is (B,T,H). Mismatch dims: hs H must equal emb.
    # In tied model, hidden H != emb. So tying Wo=E.T requires H==emb. Use emb=H here.
    # Adjust: set emb=HID. We'll handle below by using E shape (V, H).
    return loss, grads


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()

    stories, _ = corpus.load_stories()
    train_s, test_s = corpus.split(stories)
    tok = bpe.train_bpe(train_s, vocab_size=512)
    bpe.save(tok, Path("artifacts/bpe_512.json") if False else Path("artifacts/bpe_tied.json"))
    stream = gru.token_stream(tok, train_s)
    test_stream = gru.token_stream(tok, test_s)
    chunks = gru.make_chunks(stream)
    test_chunks = gru.make_chunks(test_stream)
    V = tok["vocab_size"]
    HID = 48
    EMB = HID  # tying requires emb == hid
    P = init_tied(V, emb=EMB, hid=HID, seed=0)
    pc = sum(int(v.size) for v in P.values())
    print(f"tied params {pc} (vs untied ~75920)")
    # untied baseline for comparison
    Pu = gru.init_params(V, emb=16, hid=HID, seed=0)
    print(f"untied params {gru.param_count(Pu)}")

    # training tied (reuse gru training loop but with tied forward/grad)
    # Implement minimal: use hard CE on tied logits with STE-less (direct)
    rng = np.random.default_rng(0)
    names = list(P.keys())
    M = {k: np.zeros_like(P[k]) for k in names}
    Vv = {k: np.zeros_like(P[k]) for k in names}
    step = 0
    epochs = 1 if args.quick else args.epochs
    # need forward+grad for tied model
    def fwd(P, x_ids):
        B, T = x_ids.shape
        H = P["Uz"].shape[0]
        h = np.zeros((B, H), np.float32)
        xs = P["E"][x_ids]
        hs = np.empty((B, T, H), np.float32)
        caches = []
        for t in range(T):
            x = xs[:, t]
            z = gru.sigmoid(x @ P["Wz"] + h @ P["Uz"] + P["bz"])
            r = gru.sigmoid(x @ P["Wr"] + h @ P["Ur"] + P["br"])
            rh = r * h
            n = np.tanh(x @ P["Wn"] + rh @ P["Un"] + P["bn"])
            h_new = (1 - z) * h + z * n
            caches.append((x, h, z, r, rh, n))
            h = h_new
            hs[:, t] = h
        logits = hs @ P["E"].T + P["bo"]
        return logits, caches, hs

    def loss_grad(P, x_ids, y_ids):
        logits, caches, hs = fwd(P, x_ids)
        B, T = x_ids.shape
        H = P["Uz"].shape[0]
        V = P["E"].shape[0]
        flat = logits.reshape(-1, V)
        mx = flat.max(axis=1, keepdims=True)
        ex = np.exp(flat - mx)
        prob = ex / ex.sum(axis=1, keepdims=True)
        yf = y_ids.reshape(-1)
        ntok = len(yf)
        loss = float(-np.log(np.maximum(prob[np.arange(ntok), yf], 1e-30)).mean())
        dlogits = prob.copy()
        dlogits[np.arange(ntok), yf] -= 1.0
        dlogits /= ntok
        dlogits = dlogits.reshape(B, T, V)
        grads = {k: np.zeros_like(v) for k, v in P.items()}
        # dL/dE from output (tied) + embedding
        # logits = hs @ E.T ; dL/dE = dlogits.T @ hs  (V, H)
        grads["E"] = dlogits.reshape(-1, V).T @ hs.reshape(-1, H)
        # embedding input contribution: xs = E[x_ids]; dL/dE += scatter(d_x)
        # d_x per token = dlogits @ E  (B,T,H) then scatter to E
        dx_seq = dlogits @ P["E"]  # (B,T,H)
        # backprop through GRU (same as gru) to get d_x contributions to E
        # approximate: add dx to grads E via scatter using x_ids (input token)
        # (simplified: gradient w.r.t. embedding input)
        # We'll compute per-timestep da_x and scatter
        dh_next = np.zeros((B, H), np.float32)
        for t in range(T - 1, -1, -1):
            x, h_prev, z, r, rh, n = caches[t]
            dh = dx_seq[:, t] + dh_next
            dz = dh * (n - h_prev)
            dn = dh * z
            dh_from_h = dh * (1 - z)
            da_n = dn * (1 - n * n)
            grads["Wn"] += x.T @ da_n if False else np.zeros_like(grads["Wn"])
            # input x is P["E"][x_ids[:,t]]; gradient wrt E input:
            da_x = da_n @ P["Wn"].T
            # r gate
            dr = (da_n @ P["Un"].T) * h_prev
            da_r = dr * r * (1 - r)
            da_x = da_x + da_r @ P["Wr"].T
            da_z = dz * z * (1 - z)
            da_x = da_x + da_z @ P["Wz"].T
            # scatter da_x to embedding gradient for input tokens
            np.add.at(grads["E"], x_ids[:, t], da_x)
            # update dh_next
            dh_prev = dh_from_h + (da_n @ P["Un"].T) * r + da_r @ P["Ur"].T + da_z @ P["Uz"].T
            dh_next = dh_prev
            # weight grads for gates
            grads["Wz"] += x.T @ da_z
            grads["Uz"] += h_prev.T @ da_z
            grads["bz"] += da_z.sum(axis=0)
            grads["Wr"] += x.T @ da_r
            grads["Ur"] += h_prev.T @ da_r
            grads["br"] += da_r.sum(axis=0)
            grads["Wn"] += x.T @ da_n
            grads["Un"] += rh.T @ da_n
            grads["bn"] += da_n.sum(axis=0)
        grads["bo"] += dlogits.reshape(-1, V).sum(axis=0)
        return loss, grads

    for epoch in range(epochs):
        order = rng.permutation(len(chunks))
        for start in range(0, len(order), 32):
            idx = order[start:start + 32]
            c = chunks[idx]
            loss, grads = loss_grad(P, c[:, :-1], c[:, 1:])
            norm = math.sqrt(sum(float((g * g).sum()) for g in grads.values()))
            sc = 1.0 if norm <= 5.0 else 5.0 / norm
            step += 1
            for k in names:
                g = grads[k] * sc
                M[k] = 0.9 * M[k] + 0.1 * g
                Vv[k] = 0.999 * Vv[k] + 0.001 * g * g
                P[k] -= 3e-3 * (M[k] / (1 - 0.9 ** step)) / (np.sqrt(Vv[k] / (1 - 0.999 ** step)) + 1e-8)
        # eval
        # bits per token
        def bpt(P, ch):
            logits, _, _ = fwd(P, ch[:, :-1])
            flat = logits.reshape(-1, V)
            mx = flat.max(axis=1, keepdims=True)
            logp = flat - mx - np.log(np.exp(flat - mx).sum(axis=1, keepdims=True))
            y = ch[:, 1:].reshape(-1)
            return float(-logp[np.arange(len(y)), y].mean() / math.log(2))
        print(f"epoch {epoch+1}/{epochs} loss={loss:.4f} test_bpt={bpt(P, test_chunks):.4f}", flush=True)

    # final eval
    def bpt(P, ch):
        logits, _, _ = fwd(P, ch[:, :-1])
        flat = logits.reshape(-1, V)
        mx = flat.max(axis=1, keepdims=True)
        logp = flat - mx - np.log(np.exp(flat - mx).sum(axis=1, keepdims=True))
        y = ch[:, 1:].reshape(-1)
        return float(-logp[np.arange(len(y)), y].mean() / math.log(2))
    acc = float((fwd(P, test_chunks[:, :-1])[0].argmax(-1) == test_chunks[:, 1:]).mean())
    print(f"TIED final: test_bpt={bpt(P, test_chunks):.4f} acc={acc:.4f} params={pc}")
    gru.save_npz(P, tok, Path("artifacts/gru_tied.npz"))
    print("saved artifacts/gru_tied.npz")


if __name__ == "__main__":
    main()
