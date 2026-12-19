"""Garde de finitude pour les entrees et les poids (corrige le bug B1).

Fournit des helpers reutilisables cote PC et a porter cote firmware :
- is_finite_array : verifie qu'aucun NaN/Inf n'est present.
- sanitize_inputs : remplace NaN/Inf par 0 (ou clamp) avec politique documentee.
- assert_finite_weights : verifie bornes et finitude avant sauvegarde.
"""
from __future__ import annotations

import math
from typing import Iterable

import numpy as np


def is_finite_array(x) -> bool:
    a = np.asarray(x)
    return bool(np.all(np.isfinite(a)))


def sanitize_inputs(x, policy: str = "zero") -> np.ndarray:
    """Remplace NaN/Inf. policy='zero' -> 0 ; policy='clamp' -> borne finite."""
    a = np.asarray(x, dtype=np.float64).copy()
    mask = ~np.isfinite(a)
    if not mask.any():
        return a.astype(np.float32)
    if policy == "zero":
        a[mask] = 0.0
    elif policy == "clamp":
        a = np.where(np.isnan(a), 0.0, a)
        a = np.clip(a, -1e6, 1e6)
    else:
        raise ValueError(f"politique inconnue : {policy}")
    return a.astype(np.float32)


def assert_finite_weights(P, bound: float = 1e3) -> None:
    for name, w in (P.items() if hasattr(P, "items") else enumerate(P)):
        a = np.asarray(w)
        if not np.all(np.isfinite(a)):
            raise ValueError(f"poids non finis : {name}")
        if np.max(np.abs(a)) > bound:
            raise ValueError(f"poids hors borne ({np.max(np.abs(a))}) : {name}")


def check_nan_propagation(steps: int = 1000) -> dict:
    """Simule la propagation NaN dans un accumulateur (documentation du bug B1)."""
    acc = 0.0
    nan_at = None
    for i in range(steps):
        val = 0.25 if i % 3 else float("nan")
        acc = acc * 0.9 + val * 0.1 if math.isfinite(val) else acc
        if not math.isfinite(acc) and nan_at is None:
            nan_at = i
    return {"steps": steps, "nan_appeared_at": nan_at, "final_finite": math.isfinite(acc)}