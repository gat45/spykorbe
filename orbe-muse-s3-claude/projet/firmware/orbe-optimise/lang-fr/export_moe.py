"""Export 'MoE-style' : chaque modele est un expert chargeable a la demande.

Produit un manifest.json + un fichier binaire par expert, avec offsets et
metadonnees, pour le chargement paresseux (lazy loading) sur Heltec/ESP32.
Suit JOINT_WEIGHTS_PLAN.md (reutilisation predictive, economie RAM).
Usage : python export_moe.py --out artifacts/moe
"""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

import numpy as np

import bpe
import gru_token as gru
import mlp_byte
import transformer as tr


def write_expert(name, weights_bytes, meta, out_dir):
    path = out_dir / f"{name}.bin"
    path.write_bytes(weights_bytes)
    return {"name": name, "file": path.name, "bytes": len(weights_bytes), "meta": meta}


def pack_mlp(P, bits=8):
    return mlp_byte.pack(P, bits), {"type": "mlp", "bits": bits,
                                    "params": mlp_byte.PARAM_COUNT,
                                    "shapes": [list(s) for s in mlp_byte.SHAPES]}


def pack_gru(P, tok, bits=8):
    Q, scales = gru.quantize_q8(P)
    # pack int8 + scales per tensor
    data = b""
    order = gru.PARAM_NAMES
    for k in order:
        sc = float(scales[k])
        data += struct.pack("<f", sc)
        data += Q[k].astype(np.int8).tobytes()
    meta = {"type": "gru", "bits": bits, "params": gru.param_count(P),
            "vocab": P["E"].shape[0], "emb": P["Wz"].shape[0],
            "hid": P["Uz"].shape[0], "names": order}
    return data, meta


def pack_transformer(P, meta, bits=8):
    Q, scales = tr.quantize_q8_rowwise(P)
    data = b""
    # store each tensor: ndim u8, shape, scale (per-row or scalar), int8 data
    for k in P:
        arr = Q[k]
        sc = scales[k]
        data += k.encode() + b"\x00"
        data += struct.pack("<B", arr.ndim)
        for dim in arr.shape:
            data += struct.pack("<I", dim)
        if np.ndim(sc) == 0:
            data += struct.pack("<B", 0)  # scalar
            data += struct.pack("<f", float(sc))
        else:
            data += struct.pack("<B", 1)  # per-row
            data += struct.pack("<I", len(np.asarray(sc)))
            data += np.asarray(sc, np.float32).tobytes()
        data += arr.astype(np.int8).tobytes()
    meta = {"type": "transformer", "bits": bits, "params": sum(int(v.size) for v in P.values()),
            "T": meta["T"], "d": meta["d"], "L": meta["L"], "H": meta["H"],
            "F": meta["F"], "V": meta["V"]}
    return data, meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("artifacts/moe"))
    args = ap.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)

    manifest = {"version": 1, "experts": []}

    # MLP
    stories, _ = __import__("corpus").load_stories()
    train_s, _ = __import__("corpus").split(stories)
    a = mlp_byte.pairs(train_s)
    Pmlp = mlp_byte.train(a, seed=0, epochs=5)
    data, meta = pack_mlp(Pmlp, 8)
    manifest["experts"].append(write_expert("mlp", data, meta, out))

    # GRU
    tok = bpe.train_bpe(train_s, vocab_size=512)
    bpe.save(tok, out / "bpe_512.json")
    stream = gru.token_stream(tok, train_s)
    chunks = gru.make_chunks(stream)
    Pg = gru.init_params(tok["vocab_size"], seed=0)
    gru.train(Pg, chunks, epochs=4, seed=0)
    data, meta = pack_gru(Pg, tok, 8)
    manifest["experts"].append(write_expert("gru", data, meta, out))

    # Transformer
    import corpus_full as cf
    stories2, _ = cf.load_full()
    train2, _ = cf.split_full(stories2)
    tok2 = bpe.train_bpe(train2, vocab_size=1024)
    bpe.save(tok2, out / "bpe_1024.json")
    s = np.asarray([], np.int64)
    ids = []
    for t in train2:
        ids.extend(bpe.encode(t, tok2)); ids.extend(bpe.encode("\n\n", tok2))
    s = np.asarray(ids, np.int64)
    T, d, L, H, F = 64, 96, 3, 4, 192
    chunks = tr.make_chunks(s, T)
    PT = tr.init_params(tok2["vocab_size"], T, d, L, H, F, seed=0)
    tr.train(PT, chunks, T, d, L, H, F, epochs=2, seed=0)
    data, meta = pack_transformer(PT, {"T": T, "d": d, "L": L, "H": H, "F": F, "V": tok2["vocab_size"]}, 8)
    manifest["experts"].append(write_expert("transformer", data, meta, out))

    # Save manifest
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    total = sum(e["bytes"] for e in manifest["experts"])
    print("experts:", [e["name"] for e in manifest["experts"]])
    print("total bytes:", total)
    print("manifest:", out / "manifest.json")


if __name__ == "__main__":
    main()
