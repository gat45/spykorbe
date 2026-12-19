"""Petit Transformer causal avec cache KV (NumPy pur) - etape suivante du lang-fr.

Comble le manque d'architecture "veritable modele de langage" (attention,
cache KV) tout en restant compilable/exportable en C. Entrainement sur le
corpus elargi (1 000 recits, 900/100), BPE 1024. Quantification Q8 par ligne
(chaque ligne de poids a sa propre echelle) pour limiter la degradation.

Usage : python transformer.py --epochs 4 --out artifacts/transformer.npz
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

import bpe
import corpus_full as cf


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def gelu(x):
    return 0.5 * x * (1.0 + np.tanh(np.sqrt(2.0 / np.pi) * (x + 0.044715 * x ** 3)))


def init_params(V, T, d=96, L=3, H=4, F=192, seed=0):
    rng = np.random.default_rng(seed)
    sc = 1.0 / math.sqrt(d)
    P = {
        "wte": rng.normal(0, 0.08, (V, d)).astype(np.float32),
        "wpe": rng.normal(0, 0.08, (T, d)).astype(np.float32),
    }
    for l in range(L):
        P[f"ln1g_{l}"] = np.ones(d, np.float32)
        P[f"ln1b_{l}"] = np.zeros(d, np.float32)
        P[f"Wq_{l}"] = rng.normal(0, sc, (d, d)).astype(np.float32)
        P[f"Wk_{l}"] = rng.normal(0, sc, (d, d)).astype(np.float32)
        P[f"Wv_{l}"] = rng.normal(0, sc, (d, d)).astype(np.float32)
        P[f"Wo_{l}"] = rng.normal(0, sc / math.sqrt(L * 2), (d, d)).astype(np.float32)
        P[f"ln2g_{l}"] = np.ones(d, np.float32)
        P[f"ln2b_{l}"] = np.zeros(d, np.float32)
        P[f"W1_{l}"] = rng.normal(0, sc, (d, F)).astype(np.float32)
        P[f"b1_{l}"] = np.zeros(F, np.float32)
        P[f"W2_{l}"] = rng.normal(0, sc / math.sqrt(L * 2), (F, d)).astype(np.float32)
        P[f"b2_{l}"] = np.zeros(d, np.float32)
    P["lnfg"] = np.ones(d, np.float32)
    P["lnfb"] = np.zeros(d, np.float32)
    return P


def layernorm(x, g, b, eps=1e-5):
    # x: (..., d)
    mean = x.mean(axis=-1, keepdims=True)
    var = ((x - mean) ** 2).mean(axis=-1, keepdims=True)
    inv = 1.0 / np.sqrt(var + eps)
    xhat = (x - mean) * inv
    return xhat * g + b, xhat, inv, mean


def forward(P, ids, T, d, L, H, F, want_cache=False):
    """ids: (B,T) int. Retourne logits (B,T,V). Si want_cache, retourne aussi
    les caches par couche pour la retropropagation."""
    B, Tn = ids.shape
    hd = d // H
    # embeddings
    x = P["wte"][ids] + P["wpe"][np.arange(Tn)]  # (B,T,d)
    layer_caches = []
    for l in range(L):
        # --- attention ---
        xhat1, xhat1v, inv1, mean1 = layernorm(x, P[f"ln1g_{l}"], P[f"ln1b_{l}"])
        Q = xhat1 @ P[f"Wq_{l}"]  # (B,T,d)
        K = xhat1 @ P[f"Wk_{l}"]
        Vv = xhat1 @ P[f"Wv_{l}"]
        # reshape (B,T,H,hd) -> (B,H,T,hd)
        Qh = Q.reshape(B, Tn, H, hd).transpose(0, 2, 1, 3)
        Kh = K.reshape(B, Tn, H, hd).transpose(0, 2, 1, 3)
        Vh = Vv.reshape(B, Tn, H, hd).transpose(0, 2, 1, 3)
        scores = (Qh @ Kh.transpose(0, 1, 3, 2)) / math.sqrt(hd)  # (B,H,T,T)
        # causal mask
        mask = np.triu(np.ones((Tn, Tn), dtype=bool), k=1)
        scores = np.where(mask[None, None, :, :], -1e9, scores)
        # softmax
        mx = scores.max(axis=-1, keepdims=True)
        ex = np.exp(scores - mx)
        probs = ex / ex.sum(axis=-1, keepdims=True)  # (B,H,T,T)
        attnh = probs @ Vh  # (B,H,T,hd)
        attn = attnh.transpose(0, 2, 1, 3).reshape(B, Tn, d)  # (B,T,d)
        attn_out = attn @ P[f"Wo_{l}"]
        x1 = x + attn_out
        # --- ffn ---
        xhat2, xhat2v, inv2, mean2 = layernorm(x1, P[f"ln2g_{l}"], P[f"ln2b_{l}"])
        a = xhat2 @ P[f"W1_{l}"] + P[f"b1_{l}"]  # (B,T,F)
        r = np.where(a > 0, a, 0.0).astype(np.float32)  # relu
        y = r @ P[f"W2_{l}"] + P[f"b2_{l}"]
        x2 = x1 + y
        if want_cache:
            layer_caches.append({
                "x": x, "xhat1": xhat1, "inv1": inv1,
                "Q": Q, "K": K, "V": Vv, "Qh": Qh, "Kh": Kh, "Vh": Vh,
                "probs": probs, "attn": attn, "attn_out": attn_out, "x1": x1,
                "xhat2": xhat2, "inv2": inv2, "a": a, "r": r, "y": y,
            })
        x = x2
    # final ln
    xf, xfh, invf, _ = layernorm(x, P["lnfg"], P["lnfb"])
    logits = xf @ P["wte"].T  # tied head (B,T,V)
    if want_cache:
        return logits, xf, layer_caches, xfh, invf
    return logits


def loss_and_grad(P, ids, targets, T, d, L, H, F):
    B, Tn = ids.shape
    hd = d // H
    logits, xf, caches, xfh, invf = forward(P, ids, T, d, L, H, F, want_cache=True)
    V = logits.shape[-1]
    flat = logits.reshape(-1, V)
    mx = flat.max(axis=1, keepdims=True)
    ex = np.exp(flat - mx)
    prob = ex / ex.sum(axis=1, keepdims=True)
    yf = targets.reshape(-1)
    ntok = len(yf)
    loss = float(-np.log(np.maximum(prob[np.arange(ntok), yf], 1e-30)).mean())
    dlogits = prob.copy()
    dlogits[np.arange(ntok), yf] -= 1.0
    dlogits /= ntok
    dlogits = dlogits.reshape(B, Tn, V)

    grads = {k: np.zeros_like(v) for k, v in P.items()}
    # final ln backward
    # logits = xf @ wte.T ; xf (B,T,d)
    grads["wte"] += (xf.reshape(-1, d).T @ dlogits.reshape(-1, V)).T  # (V,d)
    dh = dlogits @ P["wte"]  # (B,T,d)
    # lnf backward
    # y = g*xhat + b ; xhat = (x-mean)*inv
    g = P["lnfg"]
    dx = np.zeros_like(dh)
    # standard layernorm backward
    # d_xhat = dh * g
    d_xhat = dh * g[None, None, :]
    # inv_std stored as invf (B,T,1) broadcast
    inv = invf
    # dx = inv * (d_xhat - mean(d_xhat) - xhat * mean(d_xhat * xhat))
    mean_dxh = d_xhat.mean(axis=-1, keepdims=True)
    mean_dxh_xh = (d_xhat * xfh).mean(axis=-1, keepdims=True)
    dx = inv * (d_xhat - mean_dxh - xfh * mean_dxh_xh)
    grads["lnfg"] += (dh * xfh).sum(axis=(0, 1))
    grads["lnfb"] += dh.sum(axis=(0, 1))
    # x here is the output of last layer (before final ln). Need its value:
    # caches[-1]["x2"]? we stored x (input to layer) not x2 output. Let's recompute x2 per layer not stored fully.
    # We'll instead backprop layer by layer using stored caches; dx currently grad wrt pre-final-ln activation.
    # Need the activation before final ln = x_final. We didn't store it; recompute from caches? simpler: store in caches.
    # We'll store 'xout' in cache.
    # For now, retrieve from a stored array: add to forward cache.
    # (handled below by reading caches[-1]['xout'])
    x_final = caches[-1]["xout"]
    # backprop through layers in reverse
    dx_layer = dx  # grad wrt output of last layer (x_final)
    for l in range(L - 1, -1, -1):
        c = caches[l]
        # ffn residual: x1 + y ; grad wrt x1 = dx_layer (from residual) + grad from y
        # y = r @ W2 + b2 ; r = relu(a)
        dy = dx_layer  # grad wrt y (since residual adds)
        grads[f"W2_{l}"] += c["r"].reshape(-1, F).T @ dy.reshape(-1, d)
        grads[f"b2_{l}"] += dy.sum(axis=(0, 1))
        dr = dy @ P[f"W2_{l}"].T  # (B,T,F)
        da = dr * (c["a"] > 0).astype(np.float32)
        grads[f"W1_{l}"] += c["xhat2"].reshape(-1, d).T @ da.reshape(-1, F)
        grads[f"b1_{l}"] += da.sum(axis=(0, 1))
        dxhat2 = da @ P[f"W1_{l}"].T  # (B,T,d)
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
        # attention residual: x + attn_out
        dx1 = dx_layer + dx1_from_ffn  # grad wrt x1
        # attn_out = attn @ Wo ; attn = merged heads
        grads[f"Wo_{l}"] += c["attn"].reshape(-1, d).T @ dx1.reshape(-1, d)
        dattn = dx1 @ P[f"Wo_{l}"].T  # (B,T,d)
        dattn = dattn.reshape(B, Tn, H, hd).transpose(0, 2, 1, 3)  # (B,H,T,hd)
        # attention backward
        # attnh = probs @ Vh ; probs (B,H,T,T)
        dVh = c["probs"].transpose(0, 1, 3, 2) @ dattn  # (B,H,T,hd)
        dprobs = dattn @ c["Vh"].transpose(0, 1, 3, 2)  # (B,H,T,T)
        # softmax backward
        # dscores = probs * (dprobs - sum(dprobs*probs, axis=-1, keepdims))
        dscores = c["probs"] * (dprobs - (dprobs * c["probs"]).sum(axis=-1, keepdims=True))
        dscores /= math.sqrt(hd)
        dQh = dscores @ c["Kh"]  # (B,H,T,hd)
        dKh = dscores.transpose(0, 1, 3, 2) @ c["Qh"]  # (B,H,T,hd)
        dVh = dVh + 0  # already
        # reshape back
        dQ = dQh.transpose(0, 2, 1, 3).reshape(B, Tn, d)
        dK = dKh.transpose(0, 2, 1, 3).reshape(B, Tn, d)
        dV = dVh.transpose(0, 2, 1, 3).reshape(B, Tn, d)
        # grads Wq/Wk/Wv from xhat1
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
        # residual: x (input to layer) + attn_out; grad wrt x = dx_attn + dx_layer (from residual? careful)
        # x1 = x + attn_out, and x2 = x1 + y. We already accounted residual x1 via dx1 = dx_layer + dx1_from_ffn.
        # The grad wrt original x (input to layer) = dx_attn (grad through attn path) + dx1 (residual from x1)
        # But dx1 already includes the residual contribution from x2? Let's derive:
        # x2 = x1 + y; x1 = x + attn_out. dL/dx = dL/dx1 * d x1/dx + dL/dy * d y/dx1 * d x1/dx
        # We computed dx1 = dx_layer + dx1_from_ffn = dL/dx2 + dL/dy (through ln2) (both wrt x1).
        # Then dL/dx (through x1) = dx1 (residual x1->x) + dx_attn (grad through attn path wrt x).
        dx_prev = dx1 + dx_attn
        # embedding gradients
        if l == 0:
            # grad wrt input embeddings x = wte[ids]+wpe
            grads["wte"] += np.zeros_like(grads["wte"])
            np.add.at(grads["wte"], ids, dx_prev)
            grads["wpe"][:Tn] += dx_prev.sum(axis=0)
        # pass dx_prev to previous layer as dx_layer
        dx_layer = dx_prev

    # store xout in caches for correctness of final (already not needed)
    return loss, grads


# patch forward to store xout in each cache
_orig_forward = forward


def forward(P, ids, T, d, L, H, F, want_cache=False):
    B, Tn = ids.shape
    hd = d // H
    x = P["wte"][ids] + P["wpe"][np.arange(Tn)]
    layer_caches = []
    for l in range(L):
        xhat1, xhat1v, inv1, mean1 = layernorm(x, P[f"ln1g_{l}"], P[f"ln1b_{l}"])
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
        xhat2, xhat2v, inv2, mean2 = layernorm(x1, P[f"ln2g_{l}"], P[f"ln2b_{l}"])
        a = xhat2 @ P[f"W1_{l}"] + P[f"b1_{l}"]
        r = np.where(a > 0, a, 0.0).astype(np.float32)
        y = r @ P[f"W2_{l}"] + P[f"b2_{l}"]
        x2 = x1 + y
        if want_cache:
            layer_caches.append({
                "x": x, "xhat1": xhat1, "inv1": inv1,
                "Q": Q, "K": K, "V": Vv, "Qh": Qh, "Kh": Kh, "Vh": Vh,
                "probs": probs, "attn": attn, "attn_out": attn_out, "x1": x1,
                "xhat2": xhat2, "inv2": inv2, "a": a, "r": r, "y": y,
                "xout": x2,
            })
        x = x2
    xf, xfh, invf, _ = layernorm(x, P["lnfg"], P["lnfb"])
    logits = xf @ P["wte"].T
    if want_cache:
        return logits, xf, layer_caches, xfh, invf
    return logits


def bits_per_token(P, ids, targets, T, d, L, H, F):
    logits = forward(P, ids, T, d, L, H, F)
    flat = logits.reshape(-1, logits.shape[-1])
    mx = flat.max(axis=1, keepdims=True)
    logp = flat - mx - np.log(np.exp(flat - mx).sum(axis=1, keepdims=True))
    y = targets.reshape(-1)
    return float(-logp[np.arange(len(y)), y].mean() / math.log(2))


def accuracy(P, ids, targets, T, d, L, H, F):
    logits = forward(P, ids, T, d, L, H, F)
    return float((logits.argmax(-1) == targets).mean())


def quantize_q8_rowwise(P):
    """Q8 par ligne pour les matrices 2D, par tenseur pour les 1D."""
    Q = {}
    scales = {}
    for k, v in P.items():
        v = np.asarray(v)
        if v.ndim == 2:
            s = np.maximum(np.abs(v).max(axis=1), 1e-12) / 127.0
            s = s.astype(np.float32)
            q = np.rint(v / s[:, None]).clip(-127, 127).astype(np.int8)
        else:
            s = np.float32(max(float(np.abs(v).max()), 1e-12) / 127.0)
            q = np.rint(v / s).clip(-127, 127).astype(np.int8)
        Q[k] = q
        scales[k] = s
    return Q, scales


def dequantize(Q, scales):
    out = {}
    for k in Q:
        s = scales[k]
        if np.ndim(s) == 0 or (hasattr(s, "ndim") and s.ndim == 0):
            out[k] = Q[k].astype(np.float32) * np.float32(s)
        else:
            out[k] = Q[k].astype(np.float32) * np.asarray(s, np.float32)[:, None]
    return out


def save_npz(P, tokenizer, path, T, d, L, H, F):
    path.parent.mkdir(parents=True, exist_ok=True)
    Q, scales = quantize_q8_rowwise(P)
    arrays = {}
    for k in P:
        arrays[k + "_q"] = Q[k]
        if np.ndim(scales[k]) == 0:
            arrays[k + "_s"] = np.array(scales[k], dtype=np.float32)
        else:
            arrays[k + "_s"] = np.asarray(scales[k], dtype=np.float32)
    arrays["meta"] = np.array(json.dumps({
        "T": T, "d": d, "L": L, "H": H, "F": F,
        "V": P["wte"].shape[0],
    }))
    np.savez_compressed(path, **arrays)
    path.with_suffix(".tokenizer.json").write_text(
        json.dumps(tokenizer, separators=(",", ":")), encoding="utf-8")


def load_npz(path):
    z = np.load(path, allow_pickle=False)
    meta = json.loads(str(z["meta"]))
    T, d, L, H, F = meta["T"], meta["d"], meta["L"], meta["H"], meta["F"]
    V = meta["V"]
    Q, scales = {}, {}
    for k in list(z.keys()):
        if k.endswith("_q"):
            name = k[:-2]
            Q[name] = z[k]
            scales[name] = z[name + "_s"]
    P = dequantize(Q, scales)
    tokenizer = json.loads(path.with_suffix(".tokenizer.json").read_text(encoding="utf-8"))
    return P, tokenizer, meta


def generate(P, tokenizer, prompt, T, d, L, H, F, max_new=40, temperature=0.8,
             seed=0, greedy=False):
    rng = np.random.default_rng(seed)
    ids = bpe.encode(prompt, tokenizer)
    if not ids:
        ids = [ord(" ")]
    # KV cache par couche
    hd = d // H
    Kc = [np.zeros((1, H, T, hd), np.float32) for _ in range(L)]
    Vc = [np.zeros((1, H, T, hd), np.float32) for _ in range(L)]
    pos = 0
    out = list(ids)
    # prompt forward
    h = None
    for tok in ids:
        x = (P["wte"][tok] + P["wpe"][pos]).astype(np.float32)[None, None, :]  # (1,1,d)
        # attention with cache
        for l in range(L):
            # ln1
            mean = x.mean(axis=-1, keepdims=True)
            var = ((x - mean) ** 2).mean(axis=-1, keepdims=True)
            inv = 1.0 / np.sqrt(var + 1e-5)
            xhat1 = (x - mean) * inv
            xhat1 = xhat1 * P[f"ln1g_{l}"] + P[f"ln1b_{l}"]
            Q = xhat1 @ P[f"Wq_{l}"]  # (1,1,d)
            K = xhat1 @ P[f"Wk_{l}"]
            Vv = xhat1 @ P[f"Wv_{l}"]
            Qh = Q.reshape(1, 1, H, hd).transpose(0, 2, 1, 3)
            Kh = K.reshape(1, 1, H, hd).transpose(0, 2, 1, 3)
            Vh = Vv.reshape(1, 1, H, hd).transpose(0, 2, 1, 3)
            Kc[l][:, :, pos:pos+1, :] = Kh
            Vc[l][:, :, pos:pos+1, :] = Vh
            # attend over 0..pos
            Kfull = Kc[l][:, :, :pos+1, :]
            Vfull = Vc[l][:, :, :pos+1, :]
            scores = (Qh @ Kfull.transpose(0, 1, 3, 2)) / math.sqrt(hd)
            mx = scores.max(axis=-1, keepdims=True)
            ex = np.exp(scores - mx)
            probs = ex / ex.sum(axis=-1, keepdims=True)
            attnh = probs @ Vfull
            attn = attnh.transpose(0, 2, 1, 3).reshape(1, 1, d)
            attn_out = attn @ P[f"Wo_{l}"]
            x1 = x + attn_out
            # ln2 + ffn
            mean2 = x1.mean(axis=-1, keepdims=True)
            var2 = ((x1 - mean2) ** 2).mean(axis=-1, keepdims=True)
            inv2 = 1.0 / np.sqrt(var2 + 1e-5)
            xhat2 = (x1 - mean2) * inv2
            xhat2 = xhat2 * P[f"ln2g_{l}"] + P[f"ln2b_{l}"]
            a = xhat2 @ P[f"W1_{l}"] + P[f"b1_{l}"]
            r = np.where(a > 0, a, 0.0).astype(np.float32)
            y = r @ P[f"W2_{l}"] + P[f"b2_{l}"]
            x = x1 + y
        # final ln
        meanf = x.mean(axis=-1, keepdims=True)
        varf = ((x - meanf) ** 2).mean(axis=-1, keepdims=True)
        invf = 1.0 / np.sqrt(varf + 1e-5)
        xf = (x - meanf) * invf
        xf = xf * P["lnfg"] + P["lnfb"]
        logits = (xf @ P["wte"].T).reshape(-1)
        pos += 1
        if pos >= T:
            break
    # generate
    for _ in range(max_new):
        if greedy:
            nxt = int(logits.argmax())
        else:
            scaled = logits / max(temperature, 1e-6)
            scaled = scaled - scaled.max()
            p = np.exp(scaled)
            p = p / p.sum()
            nxt = int(rng.choice(len(p), p=p))
        out.append(nxt)
        # step one token at pos
        if pos >= T:
            break
        x = (P["wte"][nxt] + P["wpe"][pos]).astype(np.float32)[None, None, :]
        for l in range(L):
            mean = x.mean(axis=-1, keepdims=True)
            var = ((x - mean) ** 2).mean(axis=-1, keepdims=True)
            inv = 1.0 / np.sqrt(var + 1e-5)
            xhat1 = (x - mean) * inv
            xhat1 = xhat1 * P[f"ln1g_{l}"] + P[f"ln1b_{l}"]
            Q = xhat1 @ P[f"Wq_{l}"]
            K = xhat1 @ P[f"Wk_{l}"]
            Vv = xhat1 @ P[f"Wv_{l}"]
            Qh = Q.reshape(1, 1, H, hd).transpose(0, 2, 1, 3)
            Kh = K.reshape(1, 1, H, hd).transpose(0, 2, 1, 3)
            Vh = Vv.reshape(1, 1, H, hd).transpose(0, 2, 1, 3)
            Kc[l][:, :, pos:pos+1, :] = Kh
            Vc[l][:, :, pos:pos+1, :] = Vh
            Kfull = Kc[l][:, :, :pos+1, :]
            Vfull = Vc[l][:, :, :pos+1, :]
            scores = (Qh @ Kfull.transpose(0, 1, 3, 2)) / math.sqrt(hd)
            mx = scores.max(axis=-1, keepdims=True)
            ex = np.exp(scores - mx)
            probs = ex / ex.sum(axis=-1, keepdims=True)
            attnh = probs @ Vfull
            attn = attnh.transpose(0, 2, 1, 3).reshape(1, 1, d)
            attn_out = attn @ P[f"Wo_{l}"]
            x1 = x + attn_out
            mean2 = x1.mean(axis=-1, keepdims=True)
            var2 = ((x1 - mean2) ** 2).mean(axis=-1, keepdims=True)
            inv2 = 1.0 / np.sqrt(var2 + 1e-5)
            xhat2 = (x1 - mean2) * inv2
            xhat2 = xhat2 * P[f"ln2g_{l}"] + P[f"ln2b_{l}"]
            a = xhat2 @ P[f"W1_{l}"] + P[f"b1_{l}"]
            r = np.where(a > 0, a, 0.0).astype(np.float32)
            y = r @ P[f"W2_{l}"] + P[f"b2_{l}"]
            x = x1 + y
        meanf = x.mean(axis=-1, keepdims=True)
        varf = ((x - meanf) ** 2).mean(axis=-1, keepdims=True)
        invf = 1.0 / np.sqrt(varf + 1e-5)
        xf = (x - meanf) * invf
        xf = xf * P["lnfg"] + P["lnfb"]
        logits = (xf @ P["wte"].T).reshape(-1)
        pos += 1
    return bpe.decode(out, tokenizer, errors="replace")


def quantize_q4_block(P, block=32):
    """INT4 block quantization (group size 32) pour le Transformer."""
    Q = {}
    for k, v in P.items():
        flat = np.asarray(v).ravel().astype(np.float32)
        n = flat.size
        pad = (-n) % block
        work = np.concatenate([flat, np.zeros(pad, dtype=np.float32)]) if pad else flat.copy()
        work = work.reshape(-1, block)
        levels = 7
        scales = np.maximum(np.abs(work).max(axis=1), 1e-12) / levels
        q = np.rint(work / scales[:, None]).clip(-7, 7).astype(np.float32)
        Q[k] = (q * scales[:, None]).ravel()[:n].reshape(v.shape).astype(np.float32)
    return Q


def train_qat(P, chunks, T, d, L, H, F, epochs=2, batch=32, lr=1e-4, seed=0, log=None):
    """QAT INT4 : fine-tune avec quantification simulee par bloc (STE)."""
    rng = np.random.default_rng(seed + 7)
    names = list(P.keys())
    M = {k: np.zeros_like(P[k]) for k in names}
    Vv = {k: np.zeros_like(P[k]) for k in names}
    step = 0
    for epoch in range(epochs):
        order = rng.permutation(len(chunks))
        for start in range(0, len(order), batch):
            idx = order[start:start + batch]
            c = chunks[idx]
            x = c[:, :-1]; y = c[:, 1:]
            Q = quantize_q4_block(P)
            loss, grads = loss_and_grad(Q, x, y, T, d, L, H, F)
            # STE: gradient flows to FP weights
            norm = math.sqrt(sum(float((g * g).sum()) for g in grads.values()))
            scale = 1.0 if norm <= 1.0 else 1.0 / norm
            step += 1
            for k in names:
                g = grads[k] * scale
                M[k] = 0.9 * M[k] + 0.1 * g
                Vv[k] = 0.999 * Vv[k] + 0.001 * g * g
                P[k] -= lr * M[k] / (np.sqrt(Vv[k]) + 1e-8)
        if log is not None:
            Q = quantize_q4_block(P)
            bpt = bits_per_token(Q, chunks[:100, :-1], chunks[:100, 1:], T, d, L, H, F)
            log(f"qat epoch {epoch+1}/{epochs} q4 bpt={bpt:.4f}")
    return P


def train(P, chunks, T, d, L, H, F, epochs=4, batch=32, lr=2e-3, seed=0, log=None):
    rng = np.random.default_rng(seed + 99)
    names = list(P.keys())
    M = {k: np.zeros_like(P[k]) for k in names}
    Vv = {k: np.zeros_like(P[k]) for k in names}
    step = 0
    total_steps = max(1, (len(chunks) // batch) * epochs)
    for epoch in range(epochs):
        order = rng.permutation(len(chunks))
        for start in range(0, len(order), batch):
            idx = order[start:start + batch]
            c = chunks[idx]
            x = c[:, :-1]
            y = c[:, 1:]
            loss, grads = loss_and_grad(P, x, y, T, d, L, H, F)
            # clip
            norm = math.sqrt(sum(float((g * g).sum()) for g in grads.values()))
            scale = 1.0 if norm <= 1.0 else 1.0 / norm
            step += 1
            # lr schedule: warmup 100 then cosine
            if step < 100:
                cur_lr = lr * step / 100.0
            else:
                prog = (step - 100) / max(1, total_steps - 100)
                cur_lr = lr * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * min(1.0, prog))))
            for k in names:
                g = grads[k] * scale
                M[k] = 0.9 * M[k] + 0.1 * g
                Vv[k] = 0.999 * Vv[k] + 0.001 * g * g
                P[k] -= cur_lr * (M[k] / (1 - 0.9 ** step)) / (
                    np.sqrt(Vv[k] / (1 - 0.999 ** step)) + 1e-8)
        if log is not None:
            log(f"epoch {epoch + 1}/{epochs} loss={loss:.4f} lr={cur_lr:.2e}")
    return P


def make_chunks(stream, T):
    usable = (len(stream) - 1) // T * T
    body = stream[:usable + 1]
    view = np.lib.stride_tricks.sliding_window_view(body, T + 1)[::T]
    return view.astype(np.int64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--vocab", type=int, default=1024)
    ap.add_argument("--T", type=int, default=64)
    ap.add_argument("--d", type=int, default=96)
    ap.add_argument("--layers", type=int, default=3)
    ap.add_argument("--heads", type=int, default=4)
    ap.add_argument("--ff", type=int, default=192)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=Path("artifacts/transformer.npz"))
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()

    stories, digest = cf.load_full()
    train_s, test_s = cf.split_full(stories)
    tok = bpe.train_bpe(train_s, vocab_size=args.vocab)
    bpe.save(tok, Path("artifacts") / f"bpe_{args.vocab}_full.json")
    stream = np.asarray([], np.int64)
    ids = []
    for t in train_s:
        ids.extend(bpe.encode(t, tok))
        ids.extend(bpe.encode("\n\n", tok))
    stream = np.asarray(ids, np.int64)
    tids = []
    for t in test_s:
        tids.extend(bpe.encode(t, tok))
        tids.extend(bpe.encode("\n\n", tok))
    test_stream = np.asarray(tids, np.int64)

    T = args.T
    d = args.d
    L = args.layers
    H = args.heads
    F = args.ff
    V = tok["vocab_size"]
    chunks = make_chunks(stream, T)
    test_chunks = make_chunks(test_stream, T)
    print(f"corpus sha256={digest} vocab={V} train_tokens={len(stream)} "
          f"chunks={len(chunks)} test_tokens={len(test_stream)} test_chunks={len(test_chunks)}")
    P = init_params(V, T, d, L, H, F, seed=args.seed)
    pc = sum(int(v.size) for v in P.values())
    print(f"parametres {pc}  T={T} d={d} L={L} H={H} F={F}")
    epochs = 1 if args.quick else args.epochs
    P = train(P, chunks, T, d, L, H, F, epochs=epochs, seed=args.seed,
              log=lambda s: print(s, flush=True))
    fp_tr = bits_per_token(P, chunks[:, :-1], chunks[:, 1:], T, d, L, H, F)
    fp_te = bits_per_token(P, test_chunks[:, :-1], test_chunks[:, 1:], T, d, L, H, F)
    acc_te = accuracy(P, test_chunks[:, :-1], test_chunks[:, 1:], T, d, L, H, F)
    Q, scales = quantize_q8_rowwise(P)
    D = dequantize(Q, scales)
    q8_te = bits_per_token(D, test_chunks[:, :-1], test_chunks[:, 1:], T, d, L, H, F)
    train_bytes = sum(len(s.encode("utf-8")) + 2 for s in train_s)
    test_bytes = sum(len(s.encode("utf-8")) + 2 for s in test_s)
    train_bpt = len(stream)
    bpb_fp = fp_te / (test_bytes / len(test_stream))
    bpb_q8 = q8_te / (test_bytes / len(test_stream))
    print(f"fp32 train bpt={fp_tr:.5f} test bpt={fp_te:.5f} acc={acc_te:.4f}")
    print(f"q8   test  bpt={q8_te:.5f} soit {bpb_q8:.5f} bits/octet")
    out = args.out
    save_npz(P, tok, out, T, d, L, H, F)
    print("saved", out, "bytes", out.stat().st_size)
    Dtok = D
    sample = generate(Dtok, tok, "Le petit chat", T, d, L, H, F, max_new=40, greedy=True)
    print("greedy:", __import__("json").dumps(sample, ensure_ascii=False))


if __name__ == "__main__":
    main()
