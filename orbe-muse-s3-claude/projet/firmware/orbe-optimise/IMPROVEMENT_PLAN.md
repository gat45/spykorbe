# Plan d'amélioration — ORBE

Date : 17 decembre 2026

## 1. Problèmes identifiés (par ordre de gravité)

### P1 — Trois modèles confondus dans les rapports
- Fusion Mini (24 576 p, MoE, 3,662 b/t) ≠ Transformer (327 840 p, dense, 1,740 b/o) ≠ Fusion Cortex V1 (327 064 p, MoE Q4, 2,317 b/o).
- Les résultats ne sont pas comparables (corpus, tokenizers, quantification différents).
- **Action** : séparer les preuves, benchmark commun.

### P2 — N-gram améliore la prédiction mais pas la conversation
- 128 KiB, -16,8 % b/o, +17,8 pts top1.
- Le test de génération libre confirme : pas de qualité conversationnelle.
- **Action** : corpus de dialogues + évaluation humaine.

### P3 — Fusion Cortex V1 sous-performe le Transformer
- 2,317 b/o (Q4) vs 1,740 b/o (Transformer Q8).
- La différence vient de la quantification (Q4 vs Q8) et du corpus.
- **Action** : QAT INT4 sur le Transformer, comparer à Fusion Cortex V1.

### P4 — SNN non supérieur au RNN sur la mémoire symbolique
- RNN tanh : 99,83 % (8 tours), 100 % (16 tours). SNN : 95,67 %, 92,92 %.
- Règle déterministe suffit.
- **Action** : conserver le SNN pour la perception/anticipation, pas la mémoire.

### P5 — Contexte limité à 32-64 tokens
- Le Transformer utilise T=64, mais les benchmarks n-gram utilisent 1-3 tokens.
- **Action** : récurrence + attention locale pour étendre le contexte.

### P6 — Corpus trop répétitif
- TinyStories (1 000 récits synthétiques), CATIE (2 260 dialogues synthétiques).
- **Action** : corpus français distinct (PIAF, French Instruct, SmolLM3 French).

### P7 — Pas de preuve de qualité conversationnelle
- b/o et top-1 mesurent la prédiction, pas la conversation.
- **Action** : tests de génération libre + évaluation humaine.

### P8 — PIE/QACC corruption (ESP-IDF 5.x)
- Défaut de sauvegarde du registre PIE q3 lors des changements de tâche.
- **Action** : limiter PIE à une tâche par cœur, ou version corrigée.

### P9 — Absence de gestion NaN (B1)
- `orb_clip` laisse passer NaN.
- **Action** : sanitation à la frontière `orb_step`.

### P10 — Pas de reprise HFP réelle
- `plus2_hfp_select` refuse la sélection si `requested` reste vrai.
- **Action** : machine à états avec retries bornés.

## 2. Plan d'amélioration (par priorité)

### P0 — Corrections immédiates (PC)
1. Séparer les preuves des trois modèles dans tous les rapports.
2. Implémenter QAT INT4 sur le Transformer (fait : 4,6611 → 4,2293 b/t).
3. Implémenter la sanitation NaN (`finite_guard.py` déjà fait).
4. Ajouter le tokenizer binaire pour le MLP.
5. Aligner les vocabulaires GRU/Transformer (512 vs 1024) pour speculative decoding.

### P1 — Amélioration du modèle (PC)
6. Entraîner sur un corpus français plus riche (French Instruct 275 600, SmolLM3 48 663).
7. Implémenter l'Engram dans les couches internes (pas seulement en sortie).
8. Implémenter la récurrence gated (RWKV-style) pour étendre le contexte.
9. Implémenter le MoE avec poids partagés (DeaMoE) sur le Transformer.
10. Distillation depuis un modèle français plus puissant.

### P2 — Amélioration de l'architecture (PC)
11. Implémenter JEPA critique (encodeur EMA).
12. Implémenter les facteurs de rang (r=16-32).
13. Appliquer le pruning structurel au Transformer.
14. Implémenter le RWKV (O(1) mémoire).
15. Implémenter la spéculation N-gram (REST/CREST).

### P3 — Intégration firmware (cible)
16. Installer ESP-IDF 5.4+ dans WSL2.
17. Compiler le squelette standalone sur ESP32-P4.
18. Flasher et mesurer (latence, RAM, tokens/s).
19. Porter Wadamesh (ESP-Hosted 2.12.3).
20. Ajouter le SNN sur le C6.
21. Valider T01–T09.

### P4 — Évaluation (PC + cible)
22. Tests de génération libre sur phrases non vues.
23. Évaluation humaine sur 3 sessions réservées.
24. Mesure A/B/A/B (gain cognitif, latence, RAM).
25. Si pas de gain : conserver la référence.

## 3. Métriques de succès

- b/o <= 1.5 (actuel 1,74) ; top-1 >= 35 % (actuel 27,7 %).
- Taille totale < 50 Mo ; latence < 200 ms/token.
- Gain cognitif prouvé sur 3 sessions réservées.
- RAM PSRAM utilisée < 100 Ko en inférence.

## 4. Ordre d'exécution recommandé

1. Séparer les preuves (docs) — fait.
2. QAT INT4 Transformer — fait (4,6611 → 4,2293).
3. Corpus français plus riche (French Instruct, SmolLM3).
4. Engram dans les couches internes.
5. Récurrence gated (RWKV-style).
6. MoE partagé (DeaMoE).
7. JEPA critique.
8. Facteurs de rang + pruning.
9. Speculative decoding.
10. Build + flash + mesure.