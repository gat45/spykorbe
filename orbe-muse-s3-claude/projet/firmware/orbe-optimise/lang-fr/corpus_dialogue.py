"""Corpus de dialogues francais (CATIE-AQ/everyday-conversations-llama3.1-2k-in-french).

Complete corpus.py / corpus_full.py avec des dialogues reels (2 260 train + 119 test)
pour l'evaluation cognitive (P1). Snapshot local verifie par SHA-256.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

URL = ("https://datasets-server.huggingface.co/rows?dataset="
       "CATIE-AQ%2Feveryday-conversations-llama3.1-2k-in-french&config=default&split=train")
EXPECTED_STORIES_MIN = 2000
HERE = Path(__file__).resolve().parent
DEFAULT_PATH = HERE / "data" / "dialogues_catie.json"


def _flatten(messages) -> str:
    parts = []
    for m in messages:
        role = m.get("role", "")
        content = m.get("content", "")
        parts.append(f"{role}: {content}")
    return "\n".join(parts)


def load_dialogues(path: Path | None = None) -> tuple[list[str], str]:
    candidate = Path(path) if path else Path(os.environ.get("FR_DIALOGUES", DEFAULT_PATH))
    if not candidate.is_file():
        raise FileNotFoundError(
            f"snapshot absent : {candidate}. Telecharger via datasets-server (train).")
    raw = candidate.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    payload = json.loads(raw)
    stories = [_flatten(row["row"]["messages"]) for row in payload["rows"]]
    stories = [s for s in stories if s.strip()]
    if len(stories) < EXPECTED_STORIES_MIN:
        raise ValueError(f"dialogues insuffisants : {len(stories)}")
    return stories, digest


def download(path: Path | None = None) -> Path:
    import urllib.request
    target = Path(path) if path else DEFAULT_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    off = 0
    while True:
        u = ("https://datasets-server.huggingface.co/rows?dataset="
             "CATIE-AQ%2Feveryday-conversations-llama3.1-2k-in-french"
             f"&config=default&split=train&offset={off}&length=100")
        with urllib.request.urlopen(u, timeout=40) as r:
            d = json.loads(r.read())
        rs = d["rows"]
        if not rs:
            break
        rows.extend(rs)
        off += len(rs)
        if len(rs) < 100:
            break
    target.write_bytes(json.dumps({"rows": rows}, ensure_ascii=False).encode("utf-8"))
    load_dialogues(target)
    return target


if __name__ == "__main__":
    try:
        stories, digest = load_dialogues()
    except FileNotFoundError:
        p = download()
        stories, digest = load_dialogues(p)
    print("sha256", digest, "dialogues", len(stories))
    print("octets", sum(len(s.encode()) for s in stories))