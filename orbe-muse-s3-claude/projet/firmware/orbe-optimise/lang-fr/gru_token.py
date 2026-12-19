"""Petit modele de langue au niveau token : BPE + GRU (NumPy pur).

Comble le manque du banc d'origine ou le BPE n'etait relie a aucun modele.
- Tokenizer BPE (bpe.py) entraine sur les 90 recits d'apprentissage.
- GRU : plongement 16, cache 48, vocabulaire 512 (~80 000 parametres).
- Entrainement Adam + BPTT tronque (16 tokens), quantification Q8 par tenseur.
- Generation autoregressive (gloutonne ou echantillonnee).

Usage : python gru_token.py --epochs 12 --out artifacts/gru.npz
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

import bpe
from corpus import load_stories, split

EMB = 16
HID = 48
VOCAB = 512
SEQ = 16
PARAM_NAMES = ["E", "Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wo", "bo"]


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def init_params(vocab: int, emb: int = EMB, hid: int = HID, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    s = 1.0 / math.sqrt(hid)
    return {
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
        "Wo": rng.normal(0, .1, (hid, vocab)).astype(np.float32),
        "bo": np.zeros(vocab, np.float32),
    }


def param_count(P: dict) -> int:
    return sum(int(v.size) for v in P.values())


def forward(P: dict, x_ids: np.ndarray, want_cache: bool = False):
    """x_ids : (B,T) int. Retourne logits (B,T,V) [+ cache]."""
    B, T = x_ids.shape
    H = P["Uz"].shape[0]
    dtype = P["E"].dtype
    h = np.zeros((B, H), dtype)
    xs_all = P["E"][x_ids]
    hs = np.empty((B, T, H), dtype)
    cache = []
    for t in range(T):
        x = xs_all[:, t]
        z = sigmoid(x @ P["Wz"] + h @ P["Uz"] + P["bz"])
        r = sigmoid(x @ P["Wr"] + h @ P["Ur"] + P["br"])
        rh = r * h
        n = np.tanh(x @ P["Wn"] + rh @ P["Un"] + P["bn"])
        h_new = (1 - z) * h + z * n
        if want_cache:
            cache.append((x, h, z, r, rh, n))
        h = h_new
        hs[:, t] = h
    logits = hs @ P["Wo"] + P["bo"]
    return (logits, cache) if want_cache else logits


def loss_and_grad_impl(P: dict, x_ids: np.ndarray, y_ids: np.ndarray):
    """BPTT complet du GRU, perte moyennee sur B*T tokens."""
    B, T = x_ids.shape
    logits, cache = forward(P, x_ids, want_cache=True)
    # cache[t] = (x, h_prev, z, r, rh, n) ; h_new = (1-z)*h_prev + z*n
    hs = np.stack([(1 - c[2]) * c[1] + c[2] * c[5] for c in cache], axis=1)
    flat = logits.reshape(-1, logits.shape[-1])
    mx = flat.max(axis=1, keepdims=True)
    ex = np.exp(flat - mx)
    prob = ex / ex.sum(axis=1, keepdims=True)
    yf = y_ids.reshape(-1)
    n_tok = len(yf)
    loss = float(-np.log(np.maximum(prob[np.arange(n_tok), yf], 1e-30)).mean())
    dlogits = prob
    dlogits[np.arange(n_tok), yf] -= 1.0
    dlogits /= n_tok

    grads = {k: np.zeros_like(v) for k, v in P.items()}
    grads["Wo"] = hs.reshape(-1, hs.shape[-1]).T @ dlogits
    grads["bo"] = dlogits.sum(axis=0)
    dh_seq = (dlogits @ P["Wo"].T).reshape(B, T, -1)
    dh_next = np.zeros((B, P["Uz"].shape[0]), np.float32)
    for t in range(T - 1, -1, -1):
        x_t, h_prev, z, r, rh, n = cache[t]
        dh = dh_seq[:, t] + dh_next
        dz = dh * (n - h_prev)
        dn = dh * z
        dh_from_h = dh * (1 - z)
        da_n = dn * (1 - n * n)
        grads["Wn"] += x_t.T @ da_n
        grads["Un"] += rh.T @ da_n
        grads["bn"] += da_n.sum(axis=0)
        d_rh = da_n @ P["Un"].T
        dr = d_rh * h_prev
        dh_from_rh = d_rh * r
        da_r = dr * r * (1 - r)
        grads["Wr"] += x_t.T @ da_r
        grads["Ur"] += h_prev.T @ da_r
        grads["br"] += da_r.sum(axis=0)
        da_z = dz * z * (1 - z)
        grads["Wz"] += x_t.T @ da_z
        grads["Uz"] += h_prev.T @ da_z
        grads["bz"] += da_z.sum(axis=0)
        dh_prev = dh_from_h + dh_from_rh + da_r @ P["Ur"].T + da_z @ P["Uz"].T
        if True:
            da_x = da_z @ P["Wz"].T + da_r @ P["Wr"].T + da_n @ P["Wn"].T
            np.add.at(grads["E"], x_ids[:, t], da_x)
        dh_next = dh_prev
    return loss, grads


loss_and_grad = loss_and_grad_impl


def token_stream(tokenizer: dict, texts: list[str]) -> np.ndarray:
    ids: list[int] = []
    for text in texts:
        ids.extend(bpe.encode(text, tokenizer))
        ids.extend(bpe.encode("\n\n", tokenizer))
    return np.asarray(ids, np.int64)


def make_chunks(stream: np.ndarray, seq: int = SEQ) -> np.ndarray:
    usable = (len(stream) - 1) // seq * seq
    if usable < seq:
        raise ValueError("flux trop court pour la longueur de sequence")
    body = stream[:usable + 1]
    view = np.lib.stride_tricks.sliding_window_view(body, seq + 1)[::seq]
    return view.astype(np.int64)


def accuracy(P: dict, chunks: np.ndarray) -> float:
    logits = forward(P, chunks[:, :-1])
    return float((logits.argmax(-1) == chunks[:, 1:]).mean())


def bits_per_token(P: dict, chunks: np.ndarray) -> float:
    logits = forward(P, chunks[:, :-1])
    flat = logits.reshape(-1, logits.shape[-1])
    mx = flat.max(axis=1, keepdims=True)
    logp = flat - mx - np.log(np.exp(flat - mx).sum(axis=1, keepdims=True))
    y = chunks[:, 1:].reshape(-1)
    return float(-logp[np.arange(len(y)), y].mean() / math.log(2))


def train(P: dict, chunks: np.ndarray, epochs: int = 12, batch: int = 32,
          lr: float = 3e-3, seed: int = 0, log=None, max_steps: int | None = None):
    rng = np.random.default_rng(seed + 1000)
    names = [k for k in PARAM_NAMES if k in P]
    M = {k: np.zeros_like(P[k]) for k in names}
    Vv = {k: np.zeros_like(P[k]) for k in names}
    step = 0
    for epoch in range(epochs):
        order = rng.permutation(len(chunks))
        for start in range(0, len(order), batch):
            if max_steps is not None and step >= max_steps:
                break
            idx = order[start:start + batch]
            c = chunks[idx]
            loss, grads = loss_and_grad(P, c[:, :-1], c[:, 1:])
            # clip global par tenseur (comme la reference temporelle)
            norm = math.sqrt(sum(float((g * g).sum()) for g in grads.values()))
            scale = 5.0 / norm if norm > 5.0 else 1.0
            step += 1
            for k in names:
                g = grads[k] * scale
                M[k] = .9 * M[k] + .1 * g
                Vv[k] = .999 * Vv[k] + .001 * g * g
                P[k] -= lr * (M[k] / (1 - .9 ** step)) / (
                    np.sqrt(Vv[k] / (1 - .999 ** step)) + 1e-8)
        if log is not None:
            log(f"epoch {epoch + 1}/{epochs} loss={loss:.4f}")
        if max_steps is not None and step >= max_steps:
            break
    return P


def quantize_q8(P: dict) -> tuple[dict, dict]:
    scales = {}
    Q = {}
    for k, v in P.items():
        s = float(np.max(np.abs(v))) / 127.0
        if s == 0:
            s = 1.0
        scales[k] = np.float32(s)
        Q[k] = np.rint(v / s).clip(-127, 127).astype(np.int8)
    return Q, scales


def dequantize(Q: dict, scales: dict) -> dict:
    return {k: Q[k].astype(np.float32) * np.float32(scales[k]) for k in Q}


def save_npz(P: dict, tokenizer: dict, path: Path, bits: int = 8) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Q, scales = quantize_q8(P)
    arrays = {}
    for k in P:
        arrays[k + "_q"] = Q[k]
        arrays[k + "_s"] = scales[k]
    arrays["meta"] = np.array(json.dumps({
        "bits": bits, "emb": P["Wz"].shape[0], "hid": P["Uz"].shape[0],
        "vocab": P["E"].shape[0],
    }))
    np.savez_compressed(path, **arrays)
    path.with_suffix(".tokenizer.json").write_text(
        json.dumps(tokenizer, separators=(",", ":")), encoding="utf-8")


def load_npz(path: Path) -> tuple[dict, dict, dict]:
    z = np.load(path, allow_pickle=False)
    meta = json.loads(str(z["meta"]))
    Q, scales = {}, {}
    for k in PARAM_NAMES:
        if k + "_q" in z:
            Q[k] = z[k + "_q"]
            scales[k] = z[k + "_s"]
    P = dequantize(Q, scales)
    tokenizer = json.loads(
        path.with_suffix(".tokenizer.json").read_text(encoding="utf-8"))
    return P, tokenizer, meta


def generate(P: dict, tokenizer: dict, prompt: str, max_new: int = 40,
             temperature: float = 0.8, seed: int = 0, greedy: bool = False) -> str:
    rng = np.random.default_rng(seed)
    ids = bpe.encode(prompt, tokenizer)
    if not ids:
        ids = [ord(" ")]
    H = P["Uz"].shape[0]
    h = np.zeros(H, np.float32)
    out = list(ids)

    def step(tok: int, h):
        x = P["E"][tok]
        z = sigmoid(x @ P["Wz"] + h @ P["Uz"] + P["bz"])
        r = sigmoid(x @ P["Wr"] + h @ P["Ur"] + P["br"])
        n = np.tanh(x @ P["Wn"] + (r * h) @ P["Un"] + P["bn"])
        h = (1 - z) * h + z * n
        return h @ P["Wo"] + P["bo"], h

    for tok in ids:
        logits, h = step(tok, h)
    for _ in range(max_new):
        if greedy:
            nxt = int(logits.argmax())
        else:
            scaled = logits / max(temperature, 1e-6)
            scaled -= scaled.max()
            p = np.exp(scaled)
            p /= p.sum()
            nxt = int(rng.choice(len(p), p=p))
        out.append(nxt)
        logits, h = step(nxt, h)
    return bpe.decode(out, tokenizer)


def build_tokenizer(train_rows: list[str], vocab_size: int = VOCAB) -> dict:
    return bpe.train_bpe(train_rows, vocab_size=vocab_size)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--vocab", type=int, default=VOCAB)
    ap.add_argument("--hidden", type=int, default=HID)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()

    stories, digest = load_stories()
    train_s, test_s = split(stories)
    tok = build_tokenizer(train_s, args.vocab)
    tok_path = Path("artifacts") / f"bpe_{args.vocab}.json"
    tok_path.parent.mkdir(parents=True, exist_ok=True)
    bpe.save(tok, tok_path)
    stream = token_stream(tok, train_s)
    test_stream = token_stream(tok, test_s)
    chunks = make_chunks(stream)
    test_chunks = make_chunks(test_stream)
    print(f"corpus sha256={digest} vocab={tok['vocab_size']} "
          f"tokens_train={len(stream)} chunks={len(chunks)} test_tokens={len(test_stream)}")
    P = init_params(tok["vocab_size"], hid=args.hidden, seed=args.seed)
    print(f"parametres {param_count(P)}")
    epochs = 2 if args.quick else args.epochs
    P = train(P, chunks, epochs=epochs, seed=args.seed,
              log=lambda s: print(s, flush=True))
    print(f"fp32 train bpt={bits_per_token(P, chunks):.5f} acc={accuracy(P, chunks):.4f}")
    print(f"fp32 test  bpt={bits_per_token(P, test_chunks):.5f} acc={accuracy(P, test_chunks):.4f}")
    Q, scales = quantize_q8(P)
    D = dequantize(Q, scales)
    print(f"q8   test  bpt={bits_per_token(D, test_chunks):.5f} acc={accuracy(D, test_chunks):.4f}")
    out = args.out or Path("artifacts") / f"gru_v{args.vocab}_{args.seed}.npz"
    save_npz(P, tok, out)
    print("saved", out, "bytes", out.stat().st_size)
    print("sample:", json.dumps(generate(D, tok, "Le petit chat", max_new=40,
                                         seed=1, greedy=True)))


if __name__ == "__main__":
    main()
