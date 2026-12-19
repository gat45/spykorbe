"""Entrainement ORBE V2 Verified — utilise le moteur verifie.

Corrige tous les bugs identifies par l'audit :
- Sauvegarde/restauration des meilleurs poids (early stopping).
- Adam avec correction du biais.
- MoE Top-1 sparse.
- PLE par couche.
- Base partagee reelle.
- Schéma de checkpoint 2.
- Validation par differences finies.

Usage : python train_verified.py --epochs 3 --qat 1 --out artifacts/orbe_v2_verified.npz
"""
from __future__ import annotations

import argparse
import copy
import json
import math
from pathlib import Path

import numpy as np

import bpe
import corpus
import corpus_full as cf
import orbe_v2_verified as ov2v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--qat", type=int, default=1)
    ap.add_argument("--vocab", type=int, default=260)
    ap.add_argument("--T", type=int, default=16)
    ap.add_argument("--d", type=int, default=32)
    ap.add_argument("--layers", type=int, default=2)
    ap.add_argument("--heads", type=int, default=2)
    ap.add_argument("--expert", type=int, default=16)
    ap.add_argument("--rank", type=int, default=4)
    ap.add_argument("--experts", type=int, default=4)
    ap.add_argument("--ple", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--train-stories", type=int, default=100)
    ap.add_argument("--test-stories", type=int, default=20)
    ap.add_argument("--out", type=Path, default=Path("artifacts/orbe_v2_verified.npz"))
    ap.add_argument("--variant", choices=["v1", "v2"], default="v2")
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()

    stories, sha = cf.load_full()
    ts, es = cf.split_full(stories)
    ts = ts[:args.train_stories]
    es = es[:args.test_stories]
    tok = bpe.train_bpe(ts, args.vocab)
    c = ov2v.config(tok["vocab_size"], args.T, args.d, args.layers, args.heads,
                    args.expert, args.rank, args.experts, args.ple, args.variant)
    tr = ov2v.chunks(ts, tok, args.T)
    te = ov2v.chunks(es, tok, args.T)
    print(f"corpus sha256={sha} vocab={tok['vocab_size']} train_tokens={len(tr)*args.T} "
          f"chunks={len(tr)} test_tokens={len(te)*args.T}")
    print(f"config: {c}")
    epochs = 1 if args.quick else args.epochs
    qat = 0 if args.quick else args.qat
    result = ov2v.train(c, tr, te, tok, epochs, qat, args.seed, args.out, args.batch)
    bpe.save(tok, args.out.with_suffix(".tokenizer.json"))
    args.out.with_suffix(".json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
