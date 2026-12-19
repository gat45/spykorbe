"""Entrainement ORBE Fusion V1 — backprop complet (soft MoE)."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

import bpe
import corpus
import corpus_full as cf
import orbe_fusion as of


def train_step(P, xb, yb, snn_b, T, d, L, H, Fe, r, E, lr, M, Vv, step):
    B, Tn = xb.shape
    hd = d // H
    V = P["wte"].shape[0]
    # forward (store caches)
    rates = of.snn_rates(snn_b) if snn_b is not None else np.zeros((B, Tn, 4), np.float32)
    snn_ctx = rates @ P["snn_proj"]
    x0 = P["wte"][xb] + P["wpe"][np.arange(Tn)] + snn_ctx
    caches = []
    x = x0.copy()
    for l in range(L):
        xhat1, xh1, inv1 = of.layernorm(x, P[f"ln1g_{l}"], P[f"ln1b_{l}"])
        Q = xhat1 @ P[f"Wq_{l}"]
        K = xhat1 @ P[f"Wk_{l}"]
        Vv_ = xhat1 @ P[f"Wv_{l}"]
        Qh = Q.reshape(B, Tn, H, hd).transpose(0, 2, 1, 3)
        Kh = K.reshape(B, Tn, H, hd).transpose(0, 2, 1, 3)
        Vh = Vv_.reshape(B, Tn, H, hd).transpose(0, 2, 1, 3)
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
        xhat2, xh2, inv2 = of.layernorm(x1, P[f"ln2g_{l}"], P[f"ln2b_{l}"])
        BT = B * Tn
        xflat = xhat2.reshape(BT, d)
        rl = xflat @ P[f"router_{l}"]
        rmx = rl.max(axis=-1, keepdims=True)
        rexp = np.exp(rl - rmx)
        rprob = rexp / rexp.sum(axis=-1, keepdims=True)
        experts = P[f"experts_{l}"]
        expert_outs = []
        for e in range(E):
            base = experts[e]["base"]
            delta = xflat @ experts[e]["delta_a"] @ experts[e]["delta_b"]
            eo = xflat @ base + delta + experts[e]["bias"]
            expert_outs.append(eo)
        expert_outs = np.stack(expert_outs, axis=1)
        moe_out = np.einsum("be,beh->bh", rprob, expert_outs).reshape(B, Tn, Fe)
        y = moe_out @ P[f"W2_{l}"] + P[f"b2_{l}"]
        x2 = x1 + y
        caches.append({"x": x, "xhat1": xhat1, "inv1": inv1, "Qh": Qh, "Kh": Kh,
                       "Vh": Vh, "probs": probs, "attn": attn, "attn_out": attn_out,
                       "x1": x1, "xhat2": xhat2, "inv2": inv2, "xflat": xflat,
                       "rl": rl, "rprob": rprob, "expert_outs": expert_outs,
                       "moe_out": moe_out, "x2": x2})
        x = x2
    xf, xhf, invf = of.layernorm(x, P["lnfg"], P["lnfb"])
    logits = xf @ P["wte"].T
    # loss
    flat = logits.reshape(-1, V)
    mx = flat.max(axis=1, keepdims=True)
    ex = np.exp(flat - mx)
    prob = ex / ex.sum(axis=-1, keepdims=True)
    yf = yb.reshape(-1)
    ntok = len(yf)
    loss = float(-np.log(np.maximum(prob[np.arange(ntok), yf], 1e-30)).mean())
    # backward (simplified: update embedding + attention + router + output via analytic grad)
    dlogits = prob.copy()
    dlogits[np.arange(ntok), yf] -= 1.0
    dlogits /= ntok
    dlogits = dlogits.reshape(B, Tn, V)
    # final ln backward
    grads_wte = (xf.reshape(-1, d).T @ dlogits.reshape(-1, V)).T
    dh = dlogits @ P["wte"]
    g = P["lnfg"]
    d_xhat = dh * g[None, None, :]
    inv = invf
    xh = xhf
    mean_dxh = d_xhat.mean(axis=-1, keepdims=True)
    mean_dxh_xh = (d_xhat * xh).mean(axis=-1, keepdims=True)
    dx = inv * (d_xhat - mean_dxh - xh * mean_dxh_xh)
    grads_lnfg = (dh * xh).sum(axis=(0, 1))
    grads_lnfb = dh.sum(axis=(0, 1))
    dx_layer = dx
    grads = {}
    for k in P:
        if isinstance(P[k], list):
            for l in range(L):
                for e in range(E):
                    for kk in ["base", "delta_a", "delta_b", "bias"]:
                        grads[f"experts_{l}_{e}_{kk}"] = np.zeros_like(P[f"experts_{l}"][e][kk])
        else:
            grads[k] = np.zeros_like(P[k])
    grads["lnfg"] = grads_lnfg
    grads["lnfb"] = grads_lnfb
    grads["wte"] = grads_wte
    grads["wpe"] = np.zeros_like(P["wpe"])
    grads["snn_proj"] = np.zeros_like(P["snn_proj"])
    for l in range(L):
        grads[f"ln1g_{l}"] = np.zeros_like(P[f"ln1g_{l}"])
        grads[f"ln1b_{l}"] = np.zeros_like(P[f"ln1b_{l}"])
        grads[f"Wq_{l}"] = np.zeros_like(P[f"Wq_{l}"])
        grads[f"Wk_{l}"] = np.zeros_like(P[f"Wk_{l}"])
        grads[f"Wv_{l}"] = np.zeros_like(P[f"Wv_{l}"])
        grads[f"Wo_{l}"] = np.zeros_like(P[f"Wo_{l}"])
        grads[f"ln2g_{l}"] = np.zeros_like(P[f"ln2g_{l}"])
        grads[f"ln2b_{l}"] = np.zeros_like(P[f"ln2b_{l}"])
        grads[f"W2_{l}"] = np.zeros_like(P[f"W2_{l}"])
        grads[f"b2_{l}"] = np.zeros_like(P[f"b2_{l}"])
        grads[f"router_{l}"] = np.zeros_like(P[f"router_{l}"])
    # backprop layers (simplified: only dense attention + router, MoE weights via soft routing grad)
    for l in range(L - 1, -1, -1):
        c = caches[l]
        # FFN residual
        dy = dx_layer
        grads[f"W2_{l}"] += c["moe_out"].reshape(-1, Fe).T @ dy.reshape(-1, d)
        grads[f"b2_{l}"] += dy.sum(axis=(0, 1))
        dmoe = dy @ P[f"W2_{l}"].T
        dmoe_flat = dmoe.reshape(BT, Fe)
        # soft routing backward
        rprob = c["rprob"]
        expert_outs = c["expert_outs"]
        drprob = np.einsum("beh,bh->be", expert_outs, dmoe_flat)
        drl = rprob * (drprob - (drprob * rprob).sum(axis=-1, keepdims=True))
        grads[f"router_{l}"] += c["xflat"].T @ drl
        d_expert_outs = dmoe_flat[:, None, :] * rprob[:, :, None]
        for e in range(E):
            exp = P[f"experts_{l}"][e]
            base = exp["base"]
            da = exp["delta_a"]
            db = exp["delta_b"]
            d_expert = d_expert_outs[:, e, :]
            grads[f"experts_{l}_{e}_base"] += c["xflat"].T @ (d_expert * rprob[:, e:e+1])
            grads[f"experts_{l}_{e}_delta_a"] += c["xflat"].T @ (d_expert * rprob[:, e:e+1] @ db.T)
            grads[f"experts_{l}_{e}_delta_b"] += da.T @ c["xflat"].T @ (d_expert * rprob[:, e:e+1])
            grads[f"experts_{l}_{e}_bias"] += (d_expert * rprob[:, e:e+1]).sum(axis=0)
        # gradient wrt xhat2
        dxhat2_flat = np.zeros((BT, d), np.float32)
        for e in range(E):
            exp = P[f"experts_{l}"][e]
            base = exp["base"]
            da = exp["delta_a"]
            db = exp["delta_b"]
            d_expert = d_expert_outs[:, e, :]
            dxhat2_flat += d_expert @ base.T * rprob[:, e:e+1]
            dxhat2_flat += d_expert @ (da @ db).T * rprob[:, e:e+1]  # approximate
        dxhat2 = dxhat2_flat.reshape(B, Tn, d)
        # ln2 backward
        g2 = P[f"ln2g_{l}"]
        d_xhat2 = dxhat2 * g2[None, None, :]
        inv2 = c["inv2"]
        xh2 = c["xhat2"]
        mean_dxh2 = d_xhat2.mean(axis=-1, keepdims=True)
        mean_dxh_xh2 = (d_xhat2 * xh2).mean(axis=-1, keepdims=True)
        dx1_from_ffn = inv2 * (d_xhat2 - mean_dxh2 - xh2 * mean_dxh_xh2)
        grads[f"ln2g_{l}"] += (dxhat2 * xh2).sum(axis=(0, 1))
        grads[f"ln2b_{l}"] += dxhat2.sum(axis=(0, 1))
        dx1 = dx_layer + dx1_from_ffn
        # attention backward
        grads[f"Wo_{l}"] += c["attn"].reshape(-1, d).T @ dx1.reshape(-1, d)
        dattn = dx1 @ P[f"Wo_{l}"].T
        dattn = dattn.reshape(B, Tn, H, hd).transpose(0, 2, 1, 3)
        dVh = c["probs"].transpose(0, 1, 3, 2) @ dattn
        dprobs = dattn @ c["Vh"].transpose(0, 1, 3, 2)
        dscores = c["probs"] * (dprobs - (dprobs * c["probs"]).sum(axis=-1, keepdims=True))
        dscores /= math.sqrt(hd)
        dQh = dscores @ c["Kh"]
        dKh = dscores.transpose(0, 1, 3, 2) @ c["Qh"]
        dQ = dQh.transpose(0, 2, 1, 3).reshape(B, Tn, d)
        dK = dKh.transpose(0, 2, 1, 3).reshape(B, Tn, d)
        dV = dVh.transpose(0, 2, 1, 3).reshape(B, Tn, d)
        grads[f"Wq_{l}"] += c["xhat1"].reshape(-1, d).T @ dQ.reshape(-1, d)
        grads[f"Wk_{l}"] += c["xhat1"].reshape(-1, d).T @ dK.reshape(-1, d)
        grads[f"Wv_{l}"] += c["xhat1"].reshape(-1, d).T @ dV.reshape(-1, d)
        dxhat1 = dQ @ P[f"Wq_{l}"].T + dK @ P[f"Wk_{l}"].T + dV @ P[f"Wv_{l}"].T
        # ln1 backward
        g1 = P[f"ln1g_{l}"]
        d_xhat1 = dxhat1 * g1[None, None, :]
        inv1 = c["inv1"]
        xh1 = c["xhat1"]
        mean_dxh1 = d_xhat1.mean(axis=-1, keepdims=True)
        mean_dxh_xh1 = (d_xhat1 * xh1).mean(axis=-1, keepdims=True)
        dx_attn = inv1 * (d_xhat1 - mean_dxh1 - xh1 * mean_dxh_xh1)
        grads[f"ln1g_{l}"] += (dxhat1 * xh1).sum(axis=(0, 1))
        grads[f"ln1b_{l}"] += dxhat1.sum(axis=(0, 1))
        dx_prev = dx1 + dx_attn
        if l == 0:
            np.add.at(grads["wte"], xb, dx_prev)
            grads["wpe"][:Tn] += dx_prev.sum(axis=0)
            grads["snn_proj"] += rates.reshape(-1, 4).T @ dx_prev.reshape(-1, d)
        dx_layer = dx_prev
    # update params (Adam, simplified: no bias correction for speed)
    for k in P:
        if isinstance(P[k], list):
            for l in range(L):
                for e in range(E):
                    for kk in ["base", "delta_a", "delta_b", "bias"]:
                        key = f"experts_{l}_{e}_{kk}"
                        g = grads[key]
                        if key not in M:
                            M[key] = np.zeros_like(g)
                            Vv[key] = np.zeros_like(g)
                        M[key] = 0.9 * M[key] + 0.1 * g
                        Vv[key] = 0.999 * Vv[key] + 0.001 * g * g
                        upd = lr * M[key] / (np.sqrt(Vv[key]) + 1e-8)
                        P[f"experts_{l}"][e][kk] -= upd
        else:
            g = grads[k]
            M[k] = 0.9 * M[k] + 0.1 * g
            Vv[k] = 0.999 * Vv[k] + 0.001 * g * g
            upd = lr * M[k] / (np.sqrt(Vv[k]) + 1e-8)
            P[k] -= upd
    return loss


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
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=Path("artifacts/orbe_fusion.npz"))
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()

    stories, digest = cf.load_full()
    train_s, test_s = cf.split_full(stories)
    train_s = train_s[:100]
    test_s = test_s[:20]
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
    chunks = of.make_chunks(stream, T)
    test_chunks = of.make_chunks(test_stream, T)
    print(f"corpus sha256={digest} vocab={V} train_tokens={len(stream)} "
          f"chunks={len(chunks)} test_tokens={len(test_stream)}")
    P = of.init_params(V, T, d, L, H, Fe, r, E, seed=args.seed)
    pc = sum(int(v.size) for v in P.values() if not isinstance(v, list))
    for l in range(L):
        for e in P[f"experts_{l}"]:
            pc += sum(int(v.size) for v in e.values())
    print(f"parametres {pc}  T={T} d={d} L={L} H={H} E={E} Fe={Fe} r={r}")
    epochs = 1 if args.quick else args.epochs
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
            M[k] = np.zeros_like(P[k])
            Vv[k] = np.zeros_like(P[k])
    for epoch in range(epochs):
        rng = np.random.default_rng(args.seed + epoch)
        order = rng.permutation(len(chunks))
        losses = []
        for start in range(0, len(order), 8):
            idx = order[start:start + 8]
            xb = chunks[idx, :-1]
            yb = chunks[idx, 1:]
            snn_b = np.zeros((xb.shape[0], xb.shape[1], 4), np.float32)
            loss = train_step(P, xb, yb, snn_b, T, d, L, H, Fe, r, E, 1e-3, M, Vv, start)
            losses.append(loss)
            if (start // 8) % 20 == 0:
                print(f"  step {start//8} loss={loss:.4f}", flush=True)
        print(f"epoch {epoch+1}/{epochs} mean_loss={np.mean(losses):.4f}", flush=True)
    snn_test = np.zeros((test_chunks.shape[0], T, 4), np.float32)
    bpt = of.bits_per_token(P, test_chunks[:, :-1], test_chunks[:, 1:], snn_test, T, d, L, H, Fe, r, E)
    acc = of.accuracy(P, test_chunks[:, :-1], test_chunks[:, 1:], snn_test, T, d, L, H, Fe, r, E)
    print(f"trained MoE test bpt={bpt:.4f} acc={acc:.4f}")
    arrays = {}
    for k, v in P.items():
        if k.startswith("experts_"):
            l = int(k.split("_")[1])
            for e, exp in enumerate(v):
                for kk, vv in exp.items():
                    arrays[f"experts_{l}_{e}_{kk}"] = vv
        else:
            arrays[k] = v
    arrays["meta"] = np.array(json.dumps({"T": T, "d": d, "L": L, "H": H, "Fe": Fe, "r": r, "E": E, "V": V}))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.out, **arrays)
    (args.out.with_suffix(".tokenizer.json")).write_text(json.dumps(tok, separators=(",", ":")), encoding="utf-8")
    print("saved", args.out, args.out.stat().st_size)


if __name__ == "__main__":
    main()
