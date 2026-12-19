"""Export C (Q8) des petits modeles : MLP par octet et GRU BPE.

Genere des en-tetes C autonomes (poids int8 + echelle float par tenseur) et
des vecteurs de test calcules cote Python pour verifier l'inference C.

Usage :
  python export_c.py --mlp artifacts/mlp_seed0.bin --gru artifacts/gru_v512_0.npz \
                     --out artifacts/c
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

import gru_token as gru
import mlp_byte


def _fmt_float(v: float) -> str:
    return f"{np.float32(v).item():.9g}f"


def emit_i8(f, name: str, arr: np.ndarray, per_line: int = 24) -> None:
    flat = np.asarray(arr, np.int8).ravel()
    f.write(f"static const int8_t {name}[{flat.size}] = {{\n")
    for i in range(0, flat.size, per_line):
        f.write("  " + ",".join(str(int(v)) for v in flat[i:i + per_line]) + ",\n")
    f.write("};\n")


def emit_f32(f, name: str, arr: np.ndarray, per_line: int = 6) -> None:
    flat = np.asarray(arr, np.float32).ravel()
    f.write(f"static const float {name}[{flat.size}] = {{\n")
    for i in range(0, flat.size, per_line):
        f.write("  " + ",".join(_fmt_float(float(v)) for v in flat[i:i + per_line]) + ",\n")
    f.write("};\n")


def emit_u8(f, name: str, arr: np.ndarray, per_line: int = 16) -> None:
    flat = np.asarray(arr, np.uint8).ravel()
    f.write(f"static const uint8_t {name}[{flat.size}] = {{\n")
    for i in range(0, flat.size, per_line):
        f.write("  " + ",".join(str(int(v)) for v in flat[i:i + per_line]) + ",\n")
    f.write("};\n")


def emit_i32(f, name: str, arr, per_line: int = 16) -> None:
    flat = [int(v) for v in np.asarray(arr).ravel()]
    f.write(f"static const int32_t {name}[{len(flat)}] = {{\n")
    for i in range(0, len(flat), per_line):
        f.write("  " + ",".join(str(v) for v in flat[i:i + per_line]) + ",\n")
    f.write("};\n")


def export_mlp(P, out: Path, n_vectors: int = 32):
    out.mkdir(parents=True, exist_ok=True)
    Q, scales = gru.quantize_q8({f"t{i}": v for i, v in enumerate(P)})
    # quantize_q8 renvoie int8 + echelle ; on reutilise le meme format que le GRU.
    names = ["E", "W", "V"]
    Qn = {n: Q[f"t{i}"] for i, n in enumerate(names)}
    Sn = {n: scales[f"t{i}"] for i, n in enumerate(names)}
    Dd = gru.dequantize(Qn, Sn)
    D = [Dd["E"], Dd["W"], Dd["V"]]
    hdr = out / "mlp_byte_q8.h"
    with hdr.open("w", encoding="ascii") as f:
        f.write("/* Genere par lang-fr/export_c.py - ne pas editer. */\n")
        f.write("#ifndef MLP_BYTE_Q8_H\n#define MLP_BYTE_Q8_H\n#include <stdint.h>\n")
        f.write(f"#define MLP_CTX {mlp_byte.CTX}\n#define MLP_EMB 12\n")
        f.write("#define MLP_HID 64\n#define MLP_VOCAB 256\n")
        for n in names:
            f.write(f"static const float MLP_SCALE_{n} = {_fmt_float(float(Sn[n]))};\n")
            emit_i8(f, f"MLP_{n}", Qn[n])
        f.write("#endif\n")

    # Vecteurs de test : contextes reels du jeu de test, attendus = modele Q8.
    stories, _ = __import__("corpus").load_stories()
    _, test_s = __import__("corpus").split(stories)
    test_d = mlp_byte.pairs(test_s)
    rng = np.random.default_rng(20261216)
    idx = rng.choice(len(test_d), size=n_vectors, replace=False)
    ctxs = test_d[idx, :-1].astype(np.uint8)
    logits = mlp_byte.forward(D, test_d[idx])[2]
    expected = logits.argmax(1).astype(np.uint8)
    top = logits.max(1).astype(np.float32)
    vh = out / "mlp_vectors.h"
    with vh.open("w", encoding="ascii") as f:
        f.write("/* Vecteurs de test MLP (Python Q8 de reference). */\n")
        f.write("#ifndef MLP_VECTORS_H\n#define MLP_VECTORS_H\n#include <stdint.h>\n")
        f.write(f"#define MLP_NVECTORS {n_vectors}\n")
        emit_u8(f, "MLP_TEST_CTX", ctxs)
        emit_u8(f, "MLP_TEST_EXPECTED", expected)
        emit_f32(f, "MLP_TEST_TOP", top)
        f.write("#endif\n")
    return {"header": str(hdr), "vectors": str(vh), "n": n_vectors}


def gru_greedy_with_logits(P, tok, prompt: str, max_new: int):
    """Glouton, retourne (ids_entree, ids_generes, argmax par pas, logits)."""
    import bpe
    ids = bpe.encode(prompt, tok) or [ord(" ")]
    H = P["Uz"].shape[0]
    h = np.zeros(H, np.float32)

    def step(tok_id, h):
        x = P["E"][tok_id]
        z = gru.sigmoid(x @ P["Wz"] + h @ P["Uz"] + P["bz"])
        r = gru.sigmoid(x @ P["Wr"] + h @ P["Ur"] + P["br"])
        n = np.tanh(x @ P["Wn"] + (r * h) @ P["Un"] + P["bn"])
        h = (1 - z) * h + z * n
        return h @ P["Wo"] + P["bo"], h

    logits, h = step(ids[0], h)
    generated = []
    argmax = []
    all_logits = [logits.astype(np.float32)]
    for tok_id in ids[1:]:
        logits, h = step(tok_id, h)
        all_logits.append(logits.astype(np.float32))
    for _ in range(max_new):
        nxt = int(logits.argmax())
        generated.append(nxt)
        argmax.append(nxt)
        logits, h = step(nxt, h)
        all_logits.append(logits.astype(np.float32))
    return ids, generated, argmax, np.stack(all_logits), np.stack(all_logits)


def export_gru(P, tok, out: Path, prompt: str = "Le petit chat", max_new: int = 12):
    out.mkdir(parents=True, exist_ok=True)
    Q, scales = gru.quantize_q8(P)
    D = gru.dequantize(Q, scales)
    # Pour le C, on exporte les poids quantifies Q8 et leurs echelles.
    hdr = out / "gru_q8.h"
    with hdr.open("w", encoding="ascii") as f:
        f.write("/* Genere par lang-fr/export_c.py - ne pas editer. */\n")
        f.write("#ifndef GRU_Q8_H\n#define GRU_Q8_H\n#include <stdint.h>\n")
        f.write(f"#define GRU_VOCAB {P['E'].shape[0]}\n#define GRU_EMB {P['Wz'].shape[0]}\n")
        f.write(f"#define GRU_HID {P['Uz'].shape[0]}\n")
        for k in gru.PARAM_NAMES:
            f.write(f"static const float GRU_SCALE_{k} = {_fmt_float(float(scales[k]))};\n")
            emit_i8(f, f"GRU_{k}", Q[k])
        f.write("#endif\n")

    ids_in, generated, argmax, all_logits, _ = gru_greedy_with_logits(D, tok, prompt, max_new)
    # Le C consomme toute la sequence (prompt + tokens generes) et doit produire
    # le meme argmax a chaque pas que le Python.
    full = list(ids_in) + list(generated[:-1])
    n = len(full)
    # logits produits apres chaque token de full : all_logits[0..n-1] correspondent
    # aux logits *avant* de choisir le token suivant, soit apres le token i.
    logits_after = all_logits[:n]  # logits apres avoir consomme full[i]
    expected_next = [int(l.argmax()) for l in logits_after]
    # Les max_new derniers pas (a partir du dernier token du prompt) doivent
    # reproduire exactement la generation gloutonne Python.
    m = len(ids_in)
    assert expected_next[m - 1:m - 1 + max_new] == argmax
    vh = out / "gru_vectors.h"
    with vh.open("w", encoding="ascii") as f:
        f.write("/* Vecteurs de test GRU (Python Q8 de reference). */\n")
        f.write("#ifndef GRU_VECTORS_H\n#define GRU_VECTORS_H\n#include <stdint.h>\n")
        f.write(f"#define GRU_NTOK {n}\n#define GRU_NGEN {max_new}\n")
        emit_i32(f, "GRU_TEST_INPUT", full)
        emit_i32(f, "GRU_TEST_EXPECTED_NEXT", expected_next)
        same = probe_logits(D, full, all_logits)
        emit_f32(f, "GRU_TEST_PROBE_LOGITS", same)
        f.write(f"#define GRU_PROBE_STEP {n}\n")
        f.write("#endif\n")
    (out / "gru_vectors.json").write_text(json.dumps({
        "prompt": prompt, "full_ids": full, "generated": generated,
        "argmax": expected_next,
    }), encoding="utf-8")
    return {"header": str(hdr), "vectors": str(vh), "generated": generated}


def probe_logits(P, ids, all_logits):
    """Logits du Python apres avoir consomme la sequence complete ids."""
    H = P["Uz"].shape[0]
    h = np.zeros(H, np.float32)
    for tok_id in ids:
        x = P["E"][tok_id]
        z = gru.sigmoid(x @ P["Wz"] + h @ P["Uz"] + P["bz"])
        r = gru.sigmoid(x @ P["Wr"] + h @ P["Ur"] + P["br"])
        n = np.tanh(x @ P["Wn"] + (r * h) @ P["Un"] + P["bn"])
        h = (1 - z) * h + z * n
    return (h @ P["Wo"] + P["bo"]).astype(np.float32)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mlp", type=Path, default=Path("artifacts/mlp_seed0.bin"))
    ap.add_argument("--gru", type=Path, default=Path("artifacts/gru_v512_0.npz"))
    ap.add_argument("--out", type=Path, default=Path("artifacts/c"))
    args = ap.parse_args()
    P = mlp_byte.load(args.mlp, 8)
    info = export_mlp(P, args.out)
    print("mlp", info)
    if args.gru.is_file():
        G, tok, meta = gru.load_npz(args.gru)
        gi = export_gru(G, tok, args.out)
        print("gru", {k: v for k, v in gi.items() if k != "generated"})
        print("gru generated", gi["generated"])
    else:
        print("gru absent, ignore:", args.gru)


if __name__ == "__main__":
    main()
