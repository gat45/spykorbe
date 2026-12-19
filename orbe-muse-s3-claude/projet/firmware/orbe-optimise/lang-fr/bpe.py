"""Byte-level BPE tokenizer (self-contained, no external dependency).

Corrige le manque du banc d'origine : le BPE existait mais n'etait relie a
aucun modele. Ici il est entraine, serialisable et utilise par train_gru.py.

Format JSON :
  {"vocab_size": 512, "merges": [[a, b], ...], "expansions": {id: [bytes...]}}
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

CHUNK_RE = re.compile(r" ?\w+| ?[^\w\s]+|\s")


def _chunks(text: str) -> list[tuple[int, ...]]:
    return [tuple(ch.encode("utf-8")) for ch in CHUNK_RE.findall(text)]


def train_bpe(texts: list[str], vocab_size: int = 512) -> dict:
    if vocab_size < 257:
        raise ValueError("vocab_size must be >= 257")
    counts: Counter[tuple[int, ...]] = Counter()
    for text in texts:
        counts.update(_chunks(text))
    merges: list[tuple[int, int]] = []
    expansions: dict[int, bytes] = {i: bytes([i]) for i in range(256)}
    for new_id in range(256, vocab_size):
        pairs: Counter[tuple[int, int]] = Counter()
        for seq, n in counts.items():
            for a, b in zip(seq, seq[1:]):
                pairs[(a, b)] += n
        if not pairs:
            break
        (a, b), _ = max(pairs.items(), key=lambda kv: (kv[1], -kv[0][0], -kv[0][1]))
        merges.append((a, b))
        expansions[new_id] = expansions[a] + expansions[b]
        merged: Counter[tuple[int, ...]] = Counter()
        for seq, n in counts.items():
            out: list[int] = []
            i = 0
            while i < len(seq):
                if i + 1 < len(seq) and seq[i] == a and seq[i + 1] == b:
                    out.append(new_id)
                    i += 2
                else:
                    out.append(seq[i])
                    i += 1
            merged[tuple(out)] += n
        counts = merged
    return {
        "vocab_size": len(expansions),
        "merges": merges,
        "expansions": {str(k): list(v) for k, v in expansions.items()},
    }


def encode(text: str, tokenizer: dict) -> list[int]:
    merges = [tuple(m) for m in tokenizer["merges"]]
    ids: list[int] = []
    for seq in _chunks(text):
        seq = list(seq)
        for new_id, pair in enumerate(merges, start=256):
            a, b = pair
            out: list[int] = []
            i = 0
            while i < len(seq):
                if i + 1 < len(seq) and seq[i] == a and seq[i + 1] == b:
                    out.append(new_id)
                    i += 2
                else:
                    out.append(seq[i])
                    i += 1
            seq = out
        ids.extend(seq)
    return ids


def decode(ids: list[int], tokenizer: dict, errors: str = "strict") -> str:
    expansions = {int(k): bytes(v) for k, v in tokenizer["expansions"].items()}
    return b"".join(expansions[int(i)] for i in ids).decode("utf-8", errors=errors)


def save(tokenizer: dict, path: Path) -> None:
    path.write_text(json.dumps(tokenizer, separators=(",", ":")), encoding="utf-8")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_binary(tokenizer: dict, path: Path) -> None:
    """Format binaire compact : magic BPE1, vocab, merges, expansions (offsets)."""
    import struct
    merges = [tuple(m) for m in tokenizer["merges"]]
    expansions = {int(k): bytes(v) for k, v in tokenizer["expansions"].items()}
    V = tokenizer["vocab_size"]
    data = b"BPE1" + struct.pack("<II", V, len(merges))
    for a, b in merges:
        data += struct.pack("<HH", a, b)
    # expansions : pour chaque id, longueur + octets
    for i in range(V):
        e = expansions.get(i, bytes([i]) if i < 256 else b"")
        data += struct.pack("<I", len(e)) + e
    path.write_bytes(data)


def load_binary(path: Path) -> dict:
    import struct
    raw = path.read_bytes()
    assert raw[:4] == b"BPE1", "magic BPE1 attendu"
    V, nm = struct.unpack("<II", raw[4:12])
    off = 12
    merges = []
    for _ in range(nm):
        a, b = struct.unpack("<HH", raw[off:off + 4])
        merges.append([a, b])
        off += 4
    expansions = {}
    for i in range(V):
        (ln,) = struct.unpack("<I", raw[off:off + 4])
        off += 4
        expansions[str(i)] = list(raw[off:off + ln])
        off += ln
    assert off == len(raw), f"octets restants : {len(raw)-off}"
    return {"vocab_size": V, "merges": merges, "expansions": expansions}
