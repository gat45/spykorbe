"""Corpus elargi TinyStories-French : 1 000 recits (1 096 670 octets).

Complete corpus.py (100 recits, first-rows) sans le modifier. Le snapshot
data/frrows_1000.json est verifie par SHA-256 a chaque chargement.
Decoupage : 900 recits d'apprentissage, 100 de test.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

EXPECTED_SHA256 = "743722d08f1ccad03282cb9b0f9fef3809437a4b45b19bff18ad8b9d86fc2a71"
EXPECTED_STORIES = 1000
TRAIN = 900
HERE = Path(__file__).resolve().parent
DEFAULT_PATH = HERE / "data" / "frrows_1000.json"


def load_full(path: Path | None = None) -> tuple[list[str], str]:
    """Retourne les 1 000 recits (ordre du dataset) et le SHA-256 du snapshot."""
    candidate = Path(path) if path else Path(os.environ.get("FR_ROWS_1000", DEFAULT_PATH))
    if not candidate.is_file():
        raise FileNotFoundError(
            f"snapshot absent : {candidate}. Re-telecharger via datasets-server /rows "
            "(offset 0..900, length 100) puis verifier le SHA-256 attendu."
        )
    raw = candidate.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError(
            f"corpus inattendu ({candidate}) : sha256={digest}, attendu={EXPECTED_SHA256}"
        )
    payload = json.loads(raw)
    stories = list(dict.fromkeys(row["text"] for row in payload["rows"]))
    if len(stories) != EXPECTED_STORIES:
        raise ValueError(f"{EXPECTED_STORIES} recits attendus, {len(stories)} trouves")
    return stories, digest


def split_full(stories: list[str]) -> tuple[list[str], list[str]]:
    """900 recits d'apprentissage, 100 de test (le BPE n'est entraine que sur train)."""
    if len(stories) != EXPECTED_STORIES:
        raise ValueError("split_full exige les 1 000 recits")
    return stories[:TRAIN], stories[TRAIN:]


if __name__ == "__main__":
    stories, digest = load_full()
    train, test = split_full(stories)
    print("sha256", digest)
    print("recits", len(stories), "apprentissage", len(train), "test", len(test))
    print("octets apprentissage", sum(len(s.encode()) for s in train))
    print("octets test", sum(len(s.encode()) for s in test))
