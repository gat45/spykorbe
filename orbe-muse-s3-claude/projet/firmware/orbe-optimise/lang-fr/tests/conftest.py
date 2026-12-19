"""Configuration pytest : le dossier lang-fr est importable, corpus en cache."""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import pytest  # noqa: E402
import corpus  # noqa: E402


@pytest.fixture(scope="session")
def stories():
    return corpus.load_stories()[0]


@pytest.fixture(scope="session")
def splits(stories):
    return corpus.split(stories)
