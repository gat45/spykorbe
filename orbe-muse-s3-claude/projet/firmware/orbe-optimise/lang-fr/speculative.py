"""Speculative decoding : draft (GRU) propose, verify (Transformer) valide.

Demonstration du meilleur des mondes (BEST_OF_WORLDS.md section 2-3).
Le draft est plus rapide (42 k p), le verify plus precis (328 k p).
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
import transformer as tr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--K", type=int, default=4)
    ap.add_argument("--max_new", type=int, default=20)
    ap.add_argument("--prompt", type=str, default="Le petit chat")
    args = ap.parse_args()

    # draft: GRU
    GP, gtok, gmeta = gru.load_npz(Path("artifacts/gru_v512_0.npz"))
    # verify: Transformer
    TP, ttok, tmeta = tr.load_npz(Path("artifacts/transformer.npz"))
    Tcfg = (tmeta["V"], tmeta["T"], tmeta["d"], tmeta["L"], tmeta["H"], tmeta["F"])

    # use transformer tokenizer (1024) for verify; gru uses 512. Align on gru tokens.
    tok = gtok
    Vg = gmeta["vocab"] if "vocab" in gmeta else GP["E"].shape[0]
    Vt = Tcfg[0]

    # For simplicity, use same tokenizer for both (gru 512). Teacher vocab differs
    # (1024). We'll map: if vocabs differ, disable speculative (verify only).
    if Vg != Vt:
        print(f"vocab mismatch draft={Vg} verify={Vt} -> verify-only mode")
        # fall back to verify-only
        ids = bpe.encode(args.prompt, tok)
        out = list(ids)
        for _ in range(args.max_new):
            arr = np.array([out], dtype=np.int64)
            lg = tr.forward(TP, arr, *Tcfg[1:])
            out.append(int(lg[0, -1].argmax()))
        print("verify-only:", bpe.decode(out, tok, errors="replace"))
        return

    ids = bpe.encode(args.prompt, tok)
    out = list(ids)
    accepted_total = 0
    proposed_total = 0
    steps = 0
    while len(out) < len(ids) + args.max_new:
        steps += 1
        # draft proposes K tokens (greedy GRU)
        draft_tokens = []
        # run gru forward on current out to get state, then propose
        # (reuse gru.generate logic for K tokens)
        h = np.zeros(GP["Uz"].shape[0], np.float32)
        for tok_id in out:
            x = GP["E"][tok_id]
            z = gru.sigmoid(x @ GP["Wz"] + h @ GP["Uz"] + GP["bz"])
            r = gru.sigmoid(x @ GP["Wr"] + h @ GP["Ur"] + GP["br"])
            n = np.tanh(x @ GP["Wn"] + (r * h) @ GP["Un"] + GP["bn"])
            h = (1 - z) * h + z * n
        for _ in range(args.K):
            # need logits; recompute from h
            logits = h @ GP["Wo"] + GP["bo"]
            nxt = int(logits.argmax())
            draft_tokens.append(nxt)
            # advance h
            x = GP["E"][nxt]
            z = gru.sigmoid(x @ GP["Wz"] + h @ GP["Uz"] + GP["bz"])
            r = gru.sigmoid(x @ GP["Wr"] + h @ GP["Ur"] + GP["br"])
            n = np.tanh(x @ GP["Wn"] + (r * h) @ GP["Un"] + GP["bn"])
            h = (1 - z) * h + z * n
        proposed_total += len(draft_tokens)

        # verify: transformer forward on out + draft tokens
        cand = out + draft_tokens
        arr = np.array([cand], dtype=np.int64)
        lg = tr.forward(TP, arr, *Tcfg[1:])  # (1, len, V)
        # accepted prefix: positions where argmax matches draft
        accepted = 0
        for i in range(len(draft_tokens)):
            pos = len(out) - 1 + i  # logits at position pos predicts next (draft[i])
            # logits at cand[pos] predicts cand[pos+1]
            pred = int(lg[0, pos].argmax())
            if pred == draft_tokens[i]:
                accepted += 1
            else:
                break
        # append accepted draft tokens
        for i in range(accepted):
            out.append(draft_tokens[i])
        accepted_total += accepted
        # append one verified token (the verify's prediction at the rejection point)
        if len(out) < len(ids) + args.max_new:
            pos = len(out) - 1
            if pos < lg.shape[1]:
                nxt = int(lg[0, pos].argmax())
            else:
                # need recompute
                arr2 = np.array([out], dtype=np.int64)
                lg2 = tr.forward(TP, arr2, *Tcfg[1:])
                nxt = int(lg2[0, -1].argmax())
            out.append(nxt)
        if len(out) >= len(ids) + args.max_new:
            break

    text = bpe.decode(out, tok, errors="replace")
    acc_rate = accepted_total / max(1, proposed_total)
    print(f"speculative: {steps} steps, accepted {accepted_total}/{proposed_total} "
          f"({acc_rate:.1%}), total tokens {len(out)-len(ids)}")
    print("output:", text[:400])


if __name__ == "__main__":
    main()
