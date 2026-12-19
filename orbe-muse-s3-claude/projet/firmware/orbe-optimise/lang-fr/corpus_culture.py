"""Corpus de culture francaise pour l'entrainement d'ORBE.

Extrait le texte de CULTURE_FRANCAISE.md et le formate en exemples
pour l'entrainement. Inclut philosophie, litterature, musique, cinema,
humour, argumentation, biais cognitifs, expressions, culture populaire.
"""
from __future__ import annotations

import re
from pathlib import Path

CULTURE_PATH = Path(__file__).resolve().parent.parent / "CULTURE_FRANCAISE.md"


def load_culture_texts() -> list[str]:
    """Extrait les textes de culture francaise du fichier markdown."""
    if not CULTURE_PATH.is_file():
        return []
    text = CULTURE_PATH.read_text(encoding="utf-8")
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("---") or line.startswith("|"):
            continue
        line = line.lstrip("- ").strip()
        if line and len(line) > 15:
            lines.append(line)
    # Each line is an example
    return lines


def load_combined() -> list[str]:
    """Combine culture francaise (pas de TinyStories)."""
    return load_culture_texts()


if __name__ == "__main__":
    texts = load_culture_texts()
    print("Culture texts:", len(texts))
    print("Total chars:", sum(len(t) for t in texts))
    for t in texts[:5]:
        print("  -", t[:120])