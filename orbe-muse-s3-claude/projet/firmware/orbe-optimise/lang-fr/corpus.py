"""Chargement du corpus TinyStories-French et protocole 90/10.

Le snapshot de reference (96 439 octets, SHA-256
3fc5d31a81ff8151d0b5c09f3eb3c08f4870f9033942dcdae13467ab82d250ce) est
verifie a chaque chargement. Aucune donnee n'est utilisee sans ce controle.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

EXPECTED_SHA256 = "3fc5d31a81ff8151d0b5c09f3eb3c08f4870f9033942dcdae13467ab82d250ce"
URL = ("https://datasets-server.huggingface.co/first-rows?"
       "dataset=iproskurina%2FTinyStories-French&config=default&split=train")

HERE = Path(__file__).resolve().parent
DEFAULT_PATH = HERE / "data" / "frrows"


def load_stories(path: Path | None = None) -> tuple[list[str], str]:
    """Retourne les 100 recits distincts et le SHA-256 du fichier brut."""
    candidates = []
    if path is not None:
        candidates.append(Path(path))
    else:
        env = os.environ.get("FR_ROWS")
        if env:
            candidates.append(Path(env))
        candidates.append(DEFAULT_PATH)
        candidates.append(HERE / "frrows")
    raw = None
    chosen = None
    for candidate in candidates:
        if candidate.is_file():
            raw = candidate.read_bytes()
            chosen = candidate
            break
    if raw is None:
        raw = download_bytes()
        chosen = DEFAULT_PATH
        chosen.parent.mkdir(parents=True, exist_ok=True)
        chosen.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError(
            f"corpus inattendu ({chosen}) : sha256={digest}, attendu={EXPECTED_SHA256}. "
            "Le service Hugging Face peut avoir change ; re-qualifier les donnees."
        )
    payload = json.loads(raw)
    stories = list(dict.fromkeys(
        row["row"]["french-tinystories"]
        for row in payload["rows"] if not row.get("truncated_cells")
    ))
    if len(stories) != 100:
        raise ValueError(f"100 recits attendus, {len(stories)} trouves")
    return stories, digest


def split(stories: list[str]) -> tuple[list[str], list[str]]:
    """90 recits d'apprentissage, 10 de test exploratoire."""
    return stories[:90], stories[90:]


def download_bytes() -> bytes:
    from urllib.request import urlopen
    with urlopen(URL, timeout=30) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != EXPECTED_SHA256:
        raise ValueError("reponse Hugging Face differente de la reference")
    return data


def download(path: Path | None = None, force: bool = False) -> Path:
    target = Path(path) if path else DEFAULT_PATH
    if target.is_file() and not force:
        load_stories(target)
        return target
    data = download_bytes()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return target


if __name__ == "__main__":
    stories, digest = load_stories()
    train, test = split(stories)
    print("sha256", digest)
    print("recits", len(stories), "apprentissage", len(train), "test", len(test))
    print("octets apprentissage", sum(len(s.encode()) for s in train))
    print("octets test", sum(len(s.encode()) for s in test))
