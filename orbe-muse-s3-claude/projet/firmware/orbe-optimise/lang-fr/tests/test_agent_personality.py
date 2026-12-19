"""Tests de l'agent ORBE avec personnalite."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import agent_personality as ap


def test_build_prompt_prefix_contains_rules():
    p = ap.build_prompt_prefix()
    assert "ORBE" in p
    assert "P01" in p
    assert "Contraintes" in p


def test_format_response():
    r = ap.format_response("s", "p", "o", "a", "e")
    assert "Situation : s" in r
    assert "Prediction : p" in r
    assert "Objections : o" in r


def test_profile_constraints():
    assert len(ap.PROFILE["constraints"]) >= 3
    assert len(ap.RULES) == 4