"""Export C (Q8, par ligne) du Transformer causal avec cache KV.

Genere transformer_q8.h + transformer_vectors.h et un harnais C.
Usage : python export_transformer.py --model artifacts/transformer.npz --out artifacts/c
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

import transformer as tr
import bpe


def _fmt(v):
    return f"{np.float32(v).item():.9g}f"


def emit_i8(f, name, arr):
    flat = np.asarray(arr, np.int8).ravel()
    f.write(f"static const int8_t {name}[{flat.size}] = {{\n")
    for i in range(0, flat.size, 24):
        f.write("  " + ",".join(str(int(v)) for v in flat[i:i+24]) + ",\n")
    f.write("};\n")


def emit_f32(f, name, arr):
    flat = np.asarray(arr, np.float32).ravel()
    f.write(f"static const float {name}[{flat.size}] = {{\n")
    for i in range(0, flat.size, 6):
        f.write("  " + ",".join(_fmt(float(v)) for v in flat[i:i+6]) + ",\n")
    f.write("};\n")


def main():
    import numpy as np
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", type=Path, default=Path("artifacts/transformer.npz"))
    ap.add_argument("--out", type=Path, default=Path("artifacts/c"))
    ap.add_argument("--seq", type=int, default=24)
    args = ap.parse_args()

    P, tok, meta = tr.load_npz(args.model)
    T, d, L, H, F = meta["T"], meta["d"], meta["L"], meta["H"], meta["F"]
    V = meta["V"]
    hd = d // H
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    Q, scales = tr.quantize_q8_rowwise(P)
    D = tr.dequantize(Q, scales)

    # en-tete poids
    hdr = out / "transformer_q8.h"
    with hdr.open("w", encoding="ascii") as f:
        f.write("/* Genere par lang-fr/export_transformer.py */\n")
        f.write("#ifndef TRANSFORMER_Q8_H\n#define TRANSFORMER_Q8_H\n#include <stdint.h>\n")
        f.write(f"#define TR_VOCAB {V}\n#define TR_T {T}\n#define TR_D {d}\n")
        f.write(f"#define TR_L {L}\n#define TR_H {H}\n#define TR_HD {hd}\n#define TR_F {F}\n")
        # embeddings (per-row scales already)
        # wte: (V,d) -> scale per row (V,)
        f.write(f"static const float TR_SCALE_WTE = 1.0f; /* per-row below */\n")
        # store per-row scales as arrays
        def put2(name, q, sc):
            emit_i8(f, name, q)
            emit_f32(f, name + "_SCALE", np.asarray(sc, np.float32).reshape(-1))
        def put1(name, q, sc):
            emit_i8(f, name, q)
            f.write(f"static const float {name}_SCALE = {_fmt(float(sc))};\n")

        put2("TR_WTE", Q["wte"], scales["wte"])
        put2("TR_WPE", Q["wpe"], scales["wpe"])
        for l in range(L):
            put1(f"TR_LN1G_{l}", Q[f"ln1g_{l}"], scales[f"ln1g_{l}"])
            put1(f"TR_LN1B_{l}", Q[f"ln1b_{l}"], scales[f"ln1b_{l}"])
            put2(f"TR_WQ_{l}", Q[f"Wq_{l}"], scales[f"Wq_{l}"])
            put2(f"TR_WK_{l}", Q[f"Wk_{l}"], scales[f"Wk_{l}"])
            put2(f"TR_WV_{l}", Q[f"Wv_{l}"], scales[f"Wv_{l}"])
            put2(f"TR_WO_{l}", Q[f"Wo_{l}"], scales[f"Wo_{l}"])
            put1(f"TR_LN2G_{l}", Q[f"ln2g_{l}"], scales[f"ln2g_{l}"])
            put1(f"TR_LN2B_{l}", Q[f"ln2b_{l}"], scales[f"ln2b_{l}"])
            put2(f"TR_W1_{l}", Q[f"W1_{l}"], scales[f"W1_{l}"])
            put1(f"TR_B1_{l}", Q[f"b1_{l}"], scales[f"b1_{l}"])
            put2(f"TR_W2_{l}", Q[f"W2_{l}"], scales[f"W2_{l}"])
            put1(f"TR_B2_{l}", Q[f"b2_{l}"], scales[f"b2_{l}"])
        put1("TR_LNFG", Q["lnfg"], scales["lnfg"])
        put1("TR_LNFB", Q["lnfb"], scales["lnfb"])
        f.write("#endif\n")

    # vecteurs de test : sequence de tokens (prompt + greedy) et attendus
    prompt = "Le petit chat"
    ids = bpe.encode(prompt, tok)
    if not ids:
        ids = [ord(" ")]
    # greedy generation via D (Q8 dequantise)
    gen = []
    # reuse transformer.generate but capture argmax per position by re-running incremental? 
    # Simpler: run full forward on growing prefix and take argmax of last position.
    seq = list(ids)
    expected_next = []
    # initial: for each token consumed, predict next
    # We'll build full sequence of `seq_len` tokens by greedy, recording argmax after each.
    max_new = args.seq
    cur = list(ids)
    # argmax after consuming first token:
    import numpy as np
    # compute argmax per step by incremental full-forward on prefix
    all_ids = list(ids)
    # generate
    rng_state = None
    for _ in range(max_new):
        # full forward on current prefix
        arr = np.array([all_ids], dtype=np.int64)
        logits = tr.forward(D, arr, T, d, L, H, F)  # (1, len, V)
        nxt = int(logits[0, -1].argmax())
        expected_next.append(nxt)
        all_ids.append(nxt)
        if len(all_ids) >= T:
            break
    inp = all_ids[:-1]
    # expected argmax at each position = model's own argmax (not the dataset next token)
    exp = []
    for i in range(len(inp)):
        arr = np.array([all_ids[:i+1]], dtype=np.int64)
        lg = tr.forward(D, arr, T, d, L, H, F)
        exp.append(int(lg[0, -1].argmax()))
    # final logits after consuming inp
    arr = np.array([inp], dtype=np.int64)
    final_logits = tr.forward(D, arr, T, d, L, H, F)[0, -1].astype(np.float32)

    vh = out / "transformer_vectors.h"
    with vh.open("w", encoding="ascii") as f:
        f.write("/* Vecteurs de test Transformer (Python Q8 de reference). */\n")
        f.write("#ifndef TRANSFORMER_VECTORS_H\n#define TRANSFORMER_VECTORS_H\n#include <stdint.h>\n")
        f.write(f"#define TR_NIN {len(inp)}\n")
        # emit int32 array
        f.write(f"static const int32_t TR_TEST_INPUT[{len(inp)}] = {{\n")
        for i in range(0, len(inp), 16):
            f.write("  " + ",".join(str(int(v)) for v in inp[i:i+16]) + ",\n")
        f.write("};\n")
        f.write(f"static const int32_t TR_TEST_EXPECTED[{len(exp)}] = {{\n")
        for i in range(0, len(exp), 16):
            f.write("  " + ",".join(str(int(v)) for v in exp[i:i+16]) + ",\n")
        f.write("};\n")
        # final logits
        f.write(f"static const float TR_TEST_LOGITS[{V}] = {{\n")
        for i in range(0, V, 6):
            f.write("  " + ",".join(_fmt(float(v)) for v in final_logits[i:i+6]) + ",\n")
        f.write("};\n")
        f.write("#endif\n")

    (out / "transformer_vectors.json").write_text(json.dumps({
        "prompt": prompt, "input": inp, "expected": exp,
    }), encoding="utf-8")
    print("exported", hdr, vh, "seq", len(inp))


if __name__ == "__main__":
    main()
