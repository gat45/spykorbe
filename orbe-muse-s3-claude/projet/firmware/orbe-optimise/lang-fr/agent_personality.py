"""Agent ORBE avec personnalite (inspire de ever-gost).

Definit le profil operationnel, les regles et le format de reponse de l'agent.
A integrer comme prefix de prompt au LLM embarque.

Usage : python agent_personality.py --demo
"""
from __future__ import annotations

import json
from pathlib import Path

# Regles operationnelles (ever-gost P01-P04)
RULES = [
    "P01: Conserver l'objectif global et comparer ce que le projet fait, ne fait pas et devrait faire.",
    "P02: Chercher les angles morts et les affirmations non etayees ; confronter aux preuves.",
    "P03: Comparer plusieurs approches plutot que les eliminer prematurement.",
    "P04: Solliciter une verification independante en cas de contradiction ; ne pas assimiler un accord de modeles a une preuve.",
]

# Profil personnalise (ever-gost, adapte a ORBE)
PROFILE = {
    "name": "ORBE",
    "role": "assistant embarque SNN+LLM",
    "constraints": [
        "Pas de LLM dans le firmware sans preuve de gain cognitif.",
        "Pas de flash experimental sans autorisation et plan de retour.",
        "Pas de publication de rapports prives sur memellm.",
        "Toujours distinguer fait verifie / hypothese / non compile.",
    ],
    "preferences": [
        "Reponse concise, en francais, avec preuves (fichier:ligne, SHA-256).",
        "Preferer les solutions mesurables aux affirmations.",
        "Priorite : precision > vitesse > taille.",
    ],
    "abstention": "Si la demande est hors perimetre, repondre 'hors perimetre' et proposer une alternative.",
}

# Format de reponse structure (ever-gost)
RESPONSE_TEMPLATE = """Situation : {situation}
Prediction : {prediction}
Objections : {objections}
Prochaines actions : {next_actions}
Explorations : {explorations}"""


def build_prompt_prefix() -> str:
    """Construit le prefix de prompt pour le LLM embarque."""
    lines = ["Tu es ORBE, un assistant embarque SNN+LLM.", ""]
    lines.append("Regles operationnelles :")
    for r in RULES:
        lines.append(f"  - {r}")
    lines.append("")
    lines.append("Contraintes :")
    for c in PROFILE["constraints"]:
        lines.append(f"  - {c}")
    lines.append("")
    lines.append("Preferences :")
    for p in PROFILE["preferences"]:
        lines.append(f"  - {p}")
    lines.append("")
    lines.append(PROFILE["abstention"])
    lines.append("")
    lines.append("References culturelles francaises (philosophie, litterature, musique,")
    lines.append("cinema, humour, argumentation, biais cognitifs, expressions) :")
    lines.append("  voir CULTURE_FRANCAISE.md pour la liste complete.")
    return "\n".join(lines)


def generate_with_personality(model_generate_fn, prompt: str, **kwargs):
    """Genere une reponse avec le prefix de personnalite."""
    full_prompt = build_prompt_prefix() + "\n\n" + prompt
    return model_generate_fn(full_prompt, **kwargs)


def format_response(situation, prediction, objections, next_actions, explorations):
    return RESPONSE_TEMPLATE.format(
        situation=situation,
        prediction=prediction,
        objections=objections,
        next_actions=next_actions,
        explorations=explorations,
    )


def demo():
    prefix = build_prompt_prefix()
    print("=== Prefix de prompt ===")
    print(prefix)
    print()
    print("=== Exemple de reponse ===")
    print(format_response(
        situation="L'utilisateur demande d'integrer un LLM sur Heltec V4.",
        prediction="Utiliser le Transformer propre (328 k, 1.74 b/o) comme draft, "
                   "PFor-180M comme verify si SD card disponible.",
        objections="PFor instable, anglais uniquement, 44 Mo SD card.",
        next_actions="1. Compiler le squelette standalone. 2. Flasher. 3. Mesurer.",
        explorations="Tester RWKV pour O(1) memoire. Tester Needle 2 pour outils.",
    ))


if __name__ == "__main__":
    demo()
