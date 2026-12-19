# Plan maître — ORBE (SNN + langage + world model)

Date : 17 decembre 2026
Synthese de INTEGRATION_PLAN.md, JEPA_FUSION_PLAN.md, JOINT_WEIGHTS_PLAN.md,
BEST_OF_WORLDS.md, LLM_COMPARISON.md, PFOR_INTEGRATION.md, BLIND_SPOTS.md.

## 0. Etat actuel (verifie)

- PC : MLP (2,578 b/o), GRU (2,291 b/o), Transformer (1,740 b/o Q8, 328 k p),
  routeur (21/24), memoire temporelle (1 446 p), export C bit-exact, 24 tests.
- Firmware : SNN 200 cellules, world model, pas de LLM, pas de build ESP-IDF.
- Cible : ESP32-P4 (32 Mo PSRAM, 16 Mo flash, RISC-V, MIPI DSI).
- LLM candidats : PFor-180M (9 tok/s, agent), Needle 2 (1,87 tok/s, outils),
  TinyLM PLE (9,5 tok/s, texte), RWKV (O(1) memoire).
- RAM budget : 27,74 Mo max pour les poids (apres KV 1,594 Mo + 2 framebuffers 2,669 Mo).

## 1. Architecture cible

```
Observation (10 Hz)
        |
   SNN (200 cellules) -> 11 taux + anticipation
        |
   World model -> phase + demande 5 ressources
        |
   Garde deterministe (heap, DMA, PSRAM, SD, deadlines)
        |
   +-- repos profond + blocs faibles -> GRU (42 Ko)
   +-- repos + blocs moyens -> Transformer propre (340 Ko) [draft]
   +-- repos + blocs suffisants -> TinyLM PLE (14 Mo) [texte rapide]
   +-- repos + blocs + SD -> PFor-180M (44 Mo) [chat + agent]
   +-- outil necessaire -> Needle 2 (14 Mo) [tool calling]
        |
   Speculative decoding : draft (Transformer) propose K tokens,
   verify (PFor/TinyLM) valide en batch
        |
   JEPA critique -> score de coherence
        |
   Sortie courte + journal (regret)
```

## 2. Phases

### P0 — Fondations (PC, 2 semaines)
- [ ] Snapshot atomique horodate (world model).
- [ ] Multi-horizon 100 ms / 1 s.
- [ ] Prediction conditionnee par action + journal regret.
- [ ] Garde deterministe bornee.
- [ ] Sanitation NaN (finite_guard.py -> firmware).
- [ ] Tests host causalite/conservation/checkpoints.
- [ ] RWKV en NumPy (O(1) memoire) — comparer b/o et memoire.

### P1 — Banc conversationnel reel (PC + cible, 3 semaines)
- [ ] Corpus de dialogues francais (CATIE 2 260 + Claire) avec split par histoires.
- [ ] Evaluation automatique (chrF, intent accuracy, taux refus) + humaine.
- [ ] Mesures materiel p50/p95/p99, A/B/A/B.
- [ ] Speculative decoding (draft+verify) en NumPy ; mesurer gain.

### P2 — Quantification et export (PC, 2 semaines)
- [ ] QAT sur le Transformer (INT4 bloc) + export C.
- [ ] Distillation PFor/TinyLM -> petit modele (si possible).
- [ ] Facteurs de rang (r=16-32) + pruning structurel sur le Transformer.
- [ ] JEPA critique (encodeur EMA) sur le Transformer.
- [ ] Tokenizer binaire compact (BPE1, deja fait).
- [ ] Export MoE (deja fait, 409 258 o).

### P3 — Integration firmware (cible, 3-4 semaines)
- [ ] ESP-IDF composant lang_model (lazy loading + prefetch).
- [ ] Flash des poids (Transformer 340 Ko + PFor 44 Mo sur SD).
- [ ] Coexistence SNN + LLM + ecran MIPI + audio DMA (A/B/A/B).
- [ ] World model declenche l'inference (repos + blocs OK).
- [ ] Mesure latence (objectif < 200 ms/token).

### P4 — Amelioration cognitive (conditionnel)
- [ ] Memoire persistante versionnee (NVS).
- [ ] Evaluation humaine sur phrases libres.
- [ ] Si gain prouve : STDP, transfert 100->200, homoeostasie ALIF.
- [ ] Si pas de gain : conserver le SNN comme experience.

## 3. Regles non negociables

- World model = planificateur, jamais redacteur.
- SNN = contexte, jamais generateur de texte.
- Aucune action hors liste (suspendre challenger, cadence rendu, reporter NVS).
- Jamais de controle direct des appels, HP, PTT, volume, connexion.
- Pas d'allocation dans les callbacks audio.
- Sortie visuelle 11 faces dynamique preservee.

## 3b. Budget PSRAM (32 Mo, cible de conception)

| Poste | Estimation |
|---|---:|
| LLM + PLE + Engram | 3,5 Mo |
| Activations et cache | 1,0 Mo |
| SNN et World Model | 0,5 Mo |
| Affichage et LVGL | 4,0 Mo |
| Audio, ASR et TTS | 8,0 Mo |
| Mémoire et RAG | 3,0 Mo |
| Système et communications | 3,0 Mo |
| Réserve | 9,0 Mo |
| **Total** | **32,0 Mo** |

Note : enveloppes hypothétiques à mesurer séparément. La SRAM interne (768 Ko) et la mémoire DMA nécessitent leur propre budget.

## 3c. Performances estimées (P4, 360 MHz)

| Modèle | Paramètres | Poids Q4 | Scalaire | SIMD optimisé |
|---|---:|---:|---:|---:|
| Fusion Mini | 24 576 | 14 Ko | 60–180 t/s | 150–400 t/s |
| Transformer | 327 840 | 180 Ko | 8–25 t/s | 35–90 t/s |
| Fusion Cortex V1 | 327 064 | 195 Ko | 8–25 t/s | 40–100 t/s |
| ORBE-S | 1,50 M | 0,81 Mo | 3–10 t/s | 20–45 t/s |
| ORBE-M | 4,90 M | 2,63 Mo | 1–4 t/s | 8–20 t/s |
| ORBE-L | 9,84 M | 5,28 Mo | 0,5–2 t/s | 4–10 t/s |
| PFor-LLM | 180,9 M | 44 Mo | — | 9 tok/s (mesuré) |

Estimations, pas des mesures physiques. PFor est la référence réelle.

Objectif : 10–15 tok/s en inférence optimisée, 5 tok/s avec tout actif.

## 3d. Goulets d'étranglement
- Tête de sortie du LLM.
- Décompression des poids INT4.
- Concurrence avec l'audio et l'affichage.
- Débit réel de la PSRAM.
- Qualité du corpus d'entraînement.
(TinyLM : optimisation de la tête de sortie change considérablement les performances.)

## 4. Metriques de succes

- b/o <= 1.5 (actuel 1,74) ; top-1 >= 35 % (actuel 27,7 %).
- Taille totale < 50 Mo ; latence < 200 ms/token.
- Gain cognitif prouve sur 3 sessions reservees (sinon garder reference).
- RAM PSRAM utilisee < 100 Ko en inference (actuel ~410 Ko charges).

## 5. Risques

- PFor instable, anglais uniquement, SD card obligatoire.
- RWKV a valider (entraînement from scratch).
- Pas de build ESP-IDF ni flash ici.
- Si pas de gain : garder le comportement de reference.

## 6. Prochaine action immediate

1. Implementer RWKV en NumPy + entrainer + comparer.
2. QAT Transformer INT4 + export C.
3. Speculative decoding (draft+verify) en NumPy.
4. JEPA critique (encodeur EMA).
5. Pruning + facteurs de rang sur le Transformer.
6. Valider l'environnement ESP-IDF (idf_tools install) + build.