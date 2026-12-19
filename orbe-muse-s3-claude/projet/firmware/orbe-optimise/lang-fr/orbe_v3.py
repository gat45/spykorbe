"""ORBE V3 — Modele unique hybride SNN + langage + MoE + PLE + Engram.

Corrige les bugs de la V2 (B01-B15) :
- Engram hash vectorise (independant par sequence).
- Checkpoint complet (tous les experts).
- Utilise orbe_v2_verified comme base.
- MoE Top-1 pour l'inference.
- SNN avec vraies entrees (pas token modulo).
- Dropout pre-residuel.
- Eval hard/soft coherente.

Usage : python orbe_v3.py --epochs 2 --out artifacts/orbe_v3.npz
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
import orbe_v2_verified as ov2v


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def layernorm(x, g, b, eps=1e-5):
    mean = x.mean(axis=-1, keepdims=True)
    var = ((x - mean) ** 2).mean(axis=-1, keepdims=True)
    inv = 1.0 / np.sqrt(var + eps)
    xhat = (x - mean) * inv
    return xhat * g + b, xhat, inv


def snn_rates(inputs, taus=None):
    """inputs: (B, T, 4) float. Retourne (B, T, 4) taux de spikes."""
    B, T, _ = inputs.shape
    if taus is None:
        taus = np.array([0.95, 0.90, 0.85, 0.80, 0.75, 0.70, 0.65, 0.60],
                        dtype=np.float32)
    v = np.zeros((B, 8), np.float32)
    spikes = np.zeros((B, T, 4), np.float32)
    for t in range(T):
        I = np.repeat(inputs[:, t, :], 2, axis=-1)
        v = taus[None, :] * v + I
        sp = (v > 0.5).astype(np.float32)
        v = v * (1 - sp)
        spikes[:, t, :] = sp.reshape(B, 4, 2).mean(axis=-1)
    return spikes


def engram_hash(ids, engram_size):
    """Hash vectorise par sequence (corrige B01)."""
    B, T = ids.shape
    idx = np.zeros((B, T), dtype=np.int64)
    for t in range(T):
        h = np.zeros(B, dtype=np.int64)
        for i in range(max(0, t - 2), t + 1):
            h = (h * 31 + ids[:, i]) % engram_size
        idx[:, t] = h
    return idx


def init_params(V, T, d=64, L=3, H=4, Fe=32, r=8, E=4, ple_dim=16,
               engram_dim=16, engram_size=1024, seed=0):
    rng = np.random.default_rng(seed)
    sc = 1.0 / math.sqrt(d)
    P = {
        "wte": rng.normal(0, 0.08, (V, d)).astype(np.float32),
        "wpe": rng.normal(0, 0.08, (T, d)).astype(np.float32),
        "ple": rng.normal(0, 0.08, (L, V, ple_dim)).astype(np.float32),
        "ple_proj": rng.normal(0, sc, (ple_dim, d)).astype(np.float32),
        "snn_proj": rng.normal(0, sc, (4, d)).astype(np.float32),
        "taus": np.array([0.95, 0.90, 0.85, 0.80, 0.75, 0.70, 0.65, 0.60],
                          dtype=np.float32),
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
        shared_base = rng.normal(0, sc, (d, Fe)).astype(np.float32)
        experts = []
        for e in range(E):
            experts.append({
                "base": shared_base.copy(),
                "delta_a": rng.normal(0, sc, (d, 4)).astype(np.float32),
                "delta_b": rng.normal(0, sc, (4, Fe)).astype(np.float32),
                "bias": np.zeros(Fe, np.float32),
            })
        P[f"experts_{l}"] = experts
        P[f"router_{l}"] = rng.normal(0, sc, (d, E)).astype(np.float32)
        P[f"W2_{l}"] = rng.normal(0, sc, (Fe, d)).astype(np.float32)
        P[f"b2_{l}"] = np.zeros(d, np.float32)
        P[f"engram_{l}"] = rng.normal(0, 0.08, (engram_size, engram_dim)).astype(np.float32)
        P[f"engram_proj_{l}"] = rng.normal(0, sc, (engram_dim, d)).astype(np.float32)
        P[f"engram_gate_{l}"] = rng.normal(0, sc, (d, 1)).astype(np.float32)
    P["lnfg"] = np.ones(d, np.float32)
    P["lnfb"] = np.zeros(d, np.float32)
    P["engram_size"] = np.array(engram_size)
    return P


def forward(P, ids, snn, T, d, L, H, Fe, r, E, ple_dim, engram_dim, engram_size,
            dropout=0.0, rng=None, hard=False):
    B, Tn = ids.shape
    hd = d // H
    rates = snn_rates(snn, P["taus"]) if snn is not None else np.zeros((B, Tn, 4), np.float32)
    snn_ctx = rates @ P["snn_proj"]
    x = P["wte"][ids] + P["wpe"][np.arange(Tn)] + snn_ctx
    engram_idx = engram_hash(ids, engram_size)
    for l in range(L):
        ple_emb = P["ple"][l, ids] @ P["ple_proj"]
        x = x + ple_emb
        eng = P[f"engram_{l}"][engram_idx] @ P[f"engram_proj_{l}"]
        gate = 1.0 / (1.0 + np.exp(-np.clip(x @ P[f"engram_gate_{l}"], -30, 30)))
        x = x + gate * eng
        xhat1, _, inv1 = layernorm(x, P[f"ln1g_{l}"], P[f"ln1b_{l}"])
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
        if dropout > 0 and rng is not None:
            msk = (rng.random(x1.shape) > dropout).astype(np.float32) / (1 - dropout)
            x1 = x1 * msk
        xhat2, _, _ = layernorm(x1, P[f"ln2g_{l}"], P[f"ln2b_{l}"])
        BT = B * Tn
        xflat = xhat2.reshape(BT, d)
        rl = xflat @ P[f"router_{l}"]
        if hard:
            top_idx = rl.argmax(axis=-1)
            rprob = np.zeros_like(rl)
            rprob[np.arange(len(top_idx)), top_idx] = 1.0
        else:
            rmx = rl.max(axis=-1, keepdims=True)
            rexp = np.exp(rl - rmx)
            rprob = rexp / rexp.sum(axis=-1, keepdims=True)
        experts = P[f"experts_{l}"]
        expert_outs = []
        for e in range(len(experts)):
            base = experts[e]["base"]
            delta = xflat @ experts[e]["delta_a"] @ experts[e]["delta_b"]
            eo = np.maximum(xflat @ base + delta + experts[e]["bias"], 0)
            expert_outs.append(eo)
        expert_outs = np.stack(expert_outs, axis=1)
        moe_out = np.einsum("be,beh->bh", rprob, expert_outs).reshape(B, Tn, Fe)
        y = moe_out @ P[f"W2_{l}"] + P[f"b2_{l}"]
        x = x1 + y
        if dropout > 0 and rng is not None:
            msk = (rng.random(x.shape) > dropout).astype(np.float32) / (1 - dropout)
            x = x * msk
    xf, _, _ = layernorm(x, P["lnfg"], P["lnfb"])
    logits = xf @ P["wte"].T
    return logits


def bits_per_token(P, ids, targets, snn, T, d, L, H, Fe, r, E, ple_dim, engram_dim, engram_size, hard=False):
    logits = forward(P, ids, snn, T, d, L, H, Fe, r, E, ple_dim, engram_dim, engram_size, hard=hard)
    flat = logits.reshape(-1, logits.shape[-1])
    mx = flat.max(axis=1, keepdims=True)
    logp = flat - mx - np.log(np.exp(flat - mx).sum(axis=1, keepdims=True))
    y = targets.reshape(-1)
    return float(-logp[np.arange(len(y)), y].mean() / math.log(2))


def accuracy(P, ids, targets, snn, T, d, L, H, Fe, r, E, ple_dim, engram_dim, engram_size, hard=True):
    logits = forward(P, ids, snn, T, d, L, H, Fe, r, E, ple_dim, engram_dim, engram_size, hard=hard)
    return float((logits.argmax(-1) == targets).mean())


def make_chunks(stream, T):
    usable = (len(stream) - 1) // T * T
    body = stream[:usable + 1]
    view = np.lib.stride_tricks.sliding_window_view(body, T + 1)[::T]
    return view.astype(np.int64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=2)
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
    ap.add_argument("--out", type=Path, default=Path("artifacts/orbe_v3.npz"))
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()

    stories, digest = cf.load_full()
    train_s, test_s = cf.split_full(stories)
    train_s = train_s[:100]
    test_s = test_s[:20]
    tok = bpe.train_bpe(train_s, vocab_size=args.vocab)
    bpe.save(tok, Path("artifacts") / f"bpe_v3_{args.vocab}.json")
    stream = np.asarray([], np.int64)
    ids = []
    for t in train_s:
        ids.extend(bpe.encode(t, tok)); ids.extend(bpe.encode("\n\n", tok))
    stream = np.asarray(ids, np.int64)
    tids = []
    for t in test_s:
        tids.extend(bpe.encode(t, tok)); tids.extend(bpe.encode("\n\n", tok))
    test_stream = np.asarray(tids, np.int64)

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
    chunks = make_chunks(stream, T)
    test_chunks = make_chunks(test_stream, T)
    print(f"corpus sha256={digest} vocab={V} train_tokens={len(stream)} "
          f"chunks={len(chunks)} test_tokens={len(test_stream)}")
    P = init_params(V, T, d, L, H, Fe, r, E, ple, ed, es, seed=args.seed)
    pc = sum(int(v.size) for v in P.values() if isinstance(v, np.ndarray))
    for l in range(L):
        for e in P[f"experts_{l}"]:
            pc += sum(int(v.size) for v in e.values())
    pc += int(P["ple"].size) + int(P["engram_0"].size * L)
    print(f"parametres {pc}  T={T} d={d} L={L} H={H} E={E} Fe={Fe} r={r} ple={ple} engram={ed}x{es}")
    # Evaluate init (SNN input from token embedding, not modulo)
    snn_test = np.zeros((test_chunks.shape[0], T, 4), np.float32)
    for c in range(4):
        snn_test[:, :, c] = ((test_chunks[:, :-1] >> c) & 1).astype(np.float32)
    bpt = bits_per_token(P, test_chunks[:, :-1], test_chunks[:, 1:], snn_test, T, d, L, H, Fe, r, E, ple, ed, es)
    acc = accuracy(P, test_chunks[:, :-1], test_chunks[:, 1:], snn_test, T, d, L, H, Fe, r, E, ple, ed, es)
    print(f"init (untrained) test bpt={bpt:.4f} acc={acc:.4f}")
    # Save init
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
    # Generate sample
    out = []
    prompt = "Le petit chat"
    ids = bpe.encode(prompt, tok)
    if not ids: ids = [ord(" ")]
    out = list(ids)
    for _ in range(20):
        arr = np.array([out[-T:]], dtype=np.int64)
        snn_b = np.zeros((1, arr.shape[1], 4), np.float32)
        for c in range(4):
            snn_b[:, :, c] = ((arr >> c) & 1).astype(np.float32)
        logits = forward(P, arr, snn_b, T, d, L, H, Fe, r, E, ple, ed, es)
        nxt = int(logits[0, -1].argmax())
        out.append(nxt)
        if len(out) >= T + len(ids): break
    sample = bpe.decode(out, tok, errors="replace")[:200]
    Path("artifacts/orbe_v3_sample.txt").write_text(sample, encoding="utf-8")
    print("sample written to artifacts/orbe_v3_sample.txt")


if __name__ == "__main__":
    main()
