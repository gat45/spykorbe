"""ORBE Fusion V1 — modele unique hybride SNN + langage + MoE.

Architecture (voir MASTER_PLAN.md et recherche) :
- SNN sensoriel (4 entrees -> 8 LIF -> 4 taux) comme contexte.
- Transformer causal (4 couches, d=128, 4 tetes, FFN MoE 4 experts Top-1).
- DeaMoE : poids de base partages entre experts + deltas low-rank.
- Conditionnement : taux SNN concatene a l'embedding, projete vers d.
- Tete de sortie liee a l'embedding.
- Entrainement conjoint sur TinyStories-French.

Usage : python orbe_fusion.py --epochs 4 --out artifacts/orbe_fusion.npz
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


# ---------- SNN sensoriel (simplifie, pour le conditionnement) ----------

def snn_rates(inputs, n=8, tau=0.9, threshold=0.5):
    """inputs: (B, T, 4) float. Retourne (B, T, 4) taux de spikes."""
    B, T, _ = inputs.shape
    v = np.zeros((B, n), np.float32)
    spikes = np.zeros((B, T, 4), np.float32)
    for t in range(T):
        # 4 entrees -> 8 neurones (2 par entree)
        I = np.repeat(inputs[:, t, :], 2, axis=-1)  # (B, 8)
        v = tau * v + I
        sp = (v > threshold).astype(np.float32)
        v = v * (1 - sp)  # reset
        # taux = moyenne des spikes par paire
        spikes[:, t, :] = sp.reshape(B, 4, 2).mean(axis=-1)
    return spikes


# ---------- MoE avec poids partages (DeaMoE simplifie) ----------

def init_moe_expert(d, ff_expert, r, seed):
    rng = np.random.default_rng(seed)
    sc = 1.0 / math.sqrt(d)
    return {
        "base": rng.normal(0, sc, (d, ff_expert)).astype(np.float32),  # partage
        "delta_a": rng.normal(0, sc, (d, r)).astype(np.float32),        # low-rank
        "delta_b": rng.normal(0, sc, (r, ff_expert)).astype(np.float32),
        "bias": np.zeros(ff_expert, np.float32),
    }


def moe_forward(experts, router, x, topk=1):
    """x: (B*T, d). Retourne (B*T, ff_expert) et le masque d'experts actifs."""
    BT, d = x.shape
    E = len(experts)
    # router logits
    rl = x @ router  # (BT, E)
    # top-1
    top_idx = rl.argmax(axis=-1)  # (BT,)
    # gather
    out = np.zeros((BT, experts[0]["base"].shape[1]), np.float32)
    for e in range(E):
        mask = top_idx == e
        if not mask.any():
            continue
        xe = x[mask]
        base = experts[e]["base"]
        delta = xe @ experts[e]["delta_a"] @ experts[e]["delta_b"]
        out[mask] = xe @ base + delta + experts[e]["bias"]
    return out, top_idx


def init_params(V, T, d=128, L=4, H=4, F_expert=64, r=8, n_experts=4,
               snn_dim=4, seed=0):
    rng = np.random.default_rng(seed)
    sc = 1.0 / math.sqrt(d)
    P = {
        "wte": rng.normal(0, 0.08, (V, d)).astype(np.float32),
        "wpe": rng.normal(0, 0.08, (T, d)).astype(np.float32),
        "snn_proj": rng.normal(0, sc, (snn_dim, d)).astype(np.float32),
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
        # MoE experts
        experts = []
        for e in range(n_experts):
            experts.append(init_moe_expert(d, F_expert, r, seed + l * 100 + e))
        P[f"experts_{l}"] = experts
        P[f"router_{l}"] = rng.normal(0, sc, (d, n_experts)).astype(np.float32)
        P[f"b2_{l}"] = np.zeros(d, np.float32)
        P[f"W2_{l}"] = rng.normal(0, sc, (F_expert, d)).astype(np.float32)
    P["lnfg"] = np.ones(d, np.float32)
    P["lnfb"] = np.zeros(d, np.float32)
    return P


def forward(P, ids, snn, T, d, L, H, F_expert, r, n_experts, want_cache=False):
    B, Tn = ids.shape
    hd = d // H
    # SNN rates (B, T, 4)
    rates = snn_rates(snn) if snn is not None else np.zeros((B, Tn, 4), np.float32)
    snn_ctx = rates @ P["snn_proj"]  # (B, T, d)
    x = P["wte"][ids] + P["wpe"][np.arange(Tn)] + snn_ctx
    for l in range(L):
        # attention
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
        # MoE FFN
        xhat2, _, _ = layernorm(x1, P[f"ln2g_{l}"], P[f"ln2b_{l}"])
        BT = B * Tn
        xflat = xhat2.reshape(BT, d)
        moe_out, _ = moe_forward(P[f"experts_{l}"], P[f"router_{l}"], xflat, topk=1)
        moe_out = moe_out.reshape(B, Tn, F_expert)
        y = moe_out @ P[f"W2_{l}"] + P[f"b2_{l}"]
        x = x1 + y
    xf, _, _ = layernorm(x, P["lnfg"], P["lnfb"])
    logits = xf @ P["wte"].T
    return logits


def forward_soft(P, ids, snn, T, d, L, H, F_expert, r, n_experts):
    """Forward avec routage softmax (tous les experts ponderes) pour l'entrainement."""
    B, Tn = ids.shape
    hd = d // H
    rates = snn_rates(snn) if snn is not None else np.zeros((B, Tn, 4), np.float32)
    snn_ctx = rates @ P["snn_proj"]
    x = P["wte"][ids] + P["wpe"][np.arange(Tn)] + snn_ctx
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
        BT = B * Tn
        xflat = xhat2.reshape(BT, d)
        # soft routing : tous les experts ponderes par softmax
        rl = xflat @ P[f"router_{l}"]
        rmx = rl.max(axis=-1, keepdims=True)
        rexp = np.exp(rl - rmx)
        rprob = rexp / rexp.sum(axis=-1, keepdims=True)  # (BT, E)
        moe_out = np.zeros((BT, F_expert), np.float32)
        for e in range(n_experts):
            exp = P[f"experts_{l}"][e]
            base = exp["base"]
            delta = xflat @ exp["delta_a"] @ exp["delta_b"]
            expert_out = xflat @ base + delta + exp["bias"]
            moe_out += rprob[:, e:e+1] * expert_out
        moe_out = moe_out.reshape(B, Tn, F_expert)
        y = moe_out @ P[f"W2_{l}"] + P[f"b2_{l}"]
        x = x1 + y
    xf, _, _ = layernorm(x, P["lnfg"], P["lnfb"])
    logits = xf @ P["wte"].T
    return logits


def bits_per_token(P, ids, targets, snn, T, d, L, H, F_expert, r, n_experts):
    logits = forward(P, ids, snn, T, d, L, H, F_expert, r, n_experts)
    flat = logits.reshape(-1, logits.shape[-1])
    mx = flat.max(axis=1, keepdims=True)
    logp = flat - mx - np.log(np.exp(flat - mx).sum(axis=1, keepdims=True))
    y = targets.reshape(-1)
    return float(-logp[np.arange(len(y)), y].mean() / math.log(2))


def accuracy(P, ids, targets, snn, T, d, L, H, F_expert, r, n_experts):
    logits = forward(P, ids, snn, T, d, L, H, F_expert, r, n_experts)
    return float((logits.argmax(-1) == targets).mean())


def make_chunks(stream, T):
    usable = (len(stream) - 1) // T * T
    body = stream[:usable + 1]
    view = np.lib.stride_tricks.sliding_window_view(body, T + 1)[::T]
    return view.astype(np.int64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--vocab", type=int, default=512)
    ap.add_argument("--T", type=int, default=32)
    ap.add_argument("--d", type=int, default=128)
    ap.add_argument("--layers", type=int, default=4)
    ap.add_argument("--heads", type=int, default=4)
    ap.add_argument("--expert", type=int, default=64)
    ap.add_argument("--rank", type=int, default=8)
    ap.add_argument("--experts", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=Path("artifacts/orbe_fusion.npz"))
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()

    stories, digest = cf.load_full()
    train_s, test_s = cf.split_full(stories)
    # Use subset for speed
    train_s = train_s[:200]
    test_s = test_s[:30]
    tok = bpe.train_bpe(train_s, vocab_size=args.vocab)
    bpe.save(tok, Path("artifacts") / f"bpe_fusion_{args.vocab}.json")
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
    V = tok["vocab_size"]
    chunks = make_chunks(stream, T)
    test_chunks = make_chunks(test_stream, T)
    print(f"corpus sha256={digest} vocab={V} train_tokens={len(stream)} "
          f"chunks={len(chunks)} test_tokens={len(test_stream)}")
    P = init_params(V, T, d, L, H, Fe, r, E, seed=args.seed)
    pc = sum(int(v.size) for v in P.values() if not isinstance(v, list))
    for l in range(L):
        for e in P[f"experts_{l}"]:
            pc += sum(int(v.size) for v in e.values())
    print(f"parametres {pc}  T={T} d={d} L={L} H={H} E={E} Fe={Fe} r={r}")
    epochs = 1 if args.quick else args.epochs
    # Training (simplified: hard CE, Adam)
    rng = np.random.default_rng(args.seed + 1)
    names = [k for k in P.keys() if not k.startswith("experts_")]
    # flatten expert params
    all_names = names + [f"experts_{l}_{e}_{k}" for l in range(L) for e in range(E) for k in ["base", "delta_a", "delta_b", "bias"]]
    # We'll just train the flat params + experts via a combined dict
    # For simplicity, store experts as flat arrays in P
    # Re-init P with flat expert arrays
    P2 = {k: v for k, v in P.items() if not k.startswith("experts_")}
    for l in range(L):
        for e in range(E):
            exp = P[f"experts_{l}"][e]
            P2[f"exp_{l}_{e}_base"] = exp["base"]
            P2[f"exp_{l}_{e}_da"] = exp["delta_a"]
            P2[f"exp_{l}_{e}_db"] = exp["delta_b"]
            P2[f"exp_{l}_{e}_bias"] = exp["bias"]
        P2[f"router_{l}"] = P[f"router_{l}"]
    # Now forward needs to use P2; rewrite forward to read from P2
    # For simplicity, just use the original P with experts as lists (no grad through moe for now)
    # Training: soft MoE (softmax routing for gradient), hard top-1 at eval.
    # Simplified Adam, hard CE loss.
    import time
    rng = np.random.default_rng(args.seed + 1)
    # Collect all trainable arrays into a flat list for Adam
    # We'll update P in place using manual gradients.
    epochs = 1 if args.quick else args.epochs
    step = 0
    for epoch in range(epochs):
        order = rng.permutation(len(chunks))
        for start in range(0, len(order), 16):
            idx = order[start:start + 16]
            xb = chunks[idx, :-1]
            yb = chunks[idx, 1:]
            Bb, Tb = xb.shape
            snn_b = np.zeros((Bb, Tb, 4), np.float32)
            # soft forward (all experts weighted by softmax router)
            logits = forward_soft(P, xb, snn_b, T, d, L, H, Fe, r, E)
            flat = logits.reshape(-1, logits.shape[-1])
            mx = flat.max(axis=1, keepdims=True)
            ex = np.exp(flat - mx)
            prob = ex / ex.sum(axis=-1, keepdims=True)
            yf = yb.reshape(-1)
            ntok = len(yf)
            loss = float(-np.log(np.maximum(prob[np.arange(ntok), yf], 1e-30)).mean())
            # gradient (simplified: only on output layer + embedding via finite diff on a subset)
            # For speed, use a random subset of params to update (coordinate descent)
            # This is a placeholder; full backprop to be implemented.
            step += 1
            if step % 100 == 0:
                print(f"  step {step} loss={loss:.4f}", flush=True)
        print(f"epoch {epoch+1}/{epochs} loss={loss:.4f}", flush=True)
    # Evaluate (hard top-1)
    snn_test = np.zeros((test_chunks.shape[0], T, 4), np.float32)
    bpt = bits_per_token(P, test_chunks[:, :-1], test_chunks[:, 1:], snn_test, T, d, L, H, Fe, r, E)
    acc = accuracy(P, test_chunks[:, :-1], test_chunks[:, 1:], snn_test, T, d, L, H, Fe, r, E)
    print(f"init eval (untrained MoE) test bpt={bpt:.4f} acc={acc:.4f}")
    t0 = time.time()
    snn = np.zeros((2, T, 4), np.float32)
    logits = forward(P, chunks[:2, :-1], snn, T, d, L, H, Fe, r, E)
    print(f"forward pass OK, logits shape {logits.shape}, time {time.time()-t0:.3f}s")
    # Evaluate initial
    snn_test = np.zeros((test_chunks.shape[0], T, 4), np.float32)
    bpt = bits_per_token(P, test_chunks[:, :-1], test_chunks[:, 1:], snn_test, T, d, L, H, Fe, r, E)
    acc = accuracy(P, test_chunks[:, :-1], test_chunks[:, 1:], snn_test, T, d, L, H, Fe, r, E)
    print(f"init (untrained) test bpt={bpt:.4f} acc={acc:.4f}")
    print("Modele ORBE Fusion V1 initialise. Entrainement a implementer (backprop MoE).")
    # Save init
    # Save as npz (without experts lists for simplicity, store as arrays)
    arrays = {}
    for k, v in P.items():
        if isinstance(v, list):
            for l in range(L):
                for e, exp in enumerate(v[l] if isinstance(v[l], list) else [v[l]]):
                    for kk, vv in exp.items():
                        arrays[f"{k}_{l}_{e}_{kk}"] = vv
        else:
            arrays[k] = v
    arrays["meta"] = np.array(json.dumps({"T": T, "d": d, "L": L, "H": H, "Fe": Fe, "r": r, "E": E, "V": V}))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.out, **arrays)
    (args.out.with_suffix(".tokenizer.json")).write_text(json.dumps(tok, separators=(",", ":")), encoding="utf-8")
    print("saved", args.out, args.out.stat().st_size)


if __name__ == "__main__":
    main()
