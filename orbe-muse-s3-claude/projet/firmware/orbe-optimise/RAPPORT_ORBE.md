# Rapport détaillé — Projet ORBE (SNN + langage)

Date : 17 decembre 2026
Projet : SNN sensoriel + modèles de langage embarqués (lang-fr).
Cible : ESP32-P4 (32 Mo PSRAM, 16 Mo flash) ou ESP32-S3 N16R8.

## 1. Ce que fait le projet

### SNN (firmware)
- 200 cellules (50 LIF, 50 ALIF, 50 MN, 50 RF), 1 000 synapses, 4 entrées, 11 taux.
- Prédicteurs en ligne NLMS (16 features) et RLS38 (optionnel).
- Poids fixes exportés (`cortex.h`, SHA `bd1dfb60…10194115`), 4 banques INT2/4/8/16.
- World model Plus2 : prédiction de phase (74/81 exactes) et demande 5 ressources.

### Modèles de langage (PC, lang-fr)
- MLP par octet : 25 600 p, 2,578 b/o (FP32), 2,586 b/o (Q4 bloc+QAT).
- GRU BPE : 42 640 p, 5,111 b/t (2,291 b/o Q8).
- Transformer causal : 327 840 p, 4,872 b/t (1,740 b/o Q8), export C 26/26.
- Dialogue : 101 376 p, 5,2677 b/t (CATIE, 2 260 dialogues).
- Routeur : 21/24 intentions.
- Mémoire temporelle : 1 446 p (tanh/SNN).

### Quantification et export
- Q8 par tenseur et par bloc (group 32) ; QAT (STE) ; pruning 30 %.
- Export C bit-exact : MLP 32/32, GRU 16/16, Transformer 26/26.
- MoE export : 3 experts, 409 258 o total.
- Tokenizer BPE : JSON + binaire compact (BPE1).

### Tests
- 24 pytest verts ; banc complet ~51 s ; harnais C compilés/exécutés.

## 2. Ce qu'il ne fait pas
- Aucun LLM dans le firmware (pas d'attention, pas de dialogue).
- Aucun build ESP-IDF ni flash ; aucune mesure matérielle.
- Aucune validation conversation réelle ; corpus synthétique.
- Q2 inutilisable en per-tenseur (7,70 b/o) ; Q4 per-tenseur dégrade.
- RLS38 : résultats synthétiques uniquement.
- Pas de causalité démontrée ; pas de test humain.
- Pas de gestion NaN (B1) ; pas de reprise HFP ; masque spikes résiduel.
- Pas de tokenizer binaire compact pour le MLP (fait pour BPE).
- Pas de coût total mesuré ; snapshot non atomique.

## 3. Ce qu'il devrait faire
1. P0 : snapshot atomique, multi-horizon, prédiction conditionnée, garde déterministe, sanitation NaN, tests host.
2. P1 : corpus de dialogues annotés, split par histoires, évaluation auto+humaine, mesures matériel.
3. P2 : QAT Transformer INT4, distillation, facteurs de rang, pruning Transformer, JEPA critique.
4. P3 : intégration firmware (composant lang_model, préfill/décodage, coexistence SNN+LLM+écran+audio).
5. P4 : mémoire persistante, évaluation humaine, STDP/transfert (si gain prouvé).

## 3b. Separation des preuves (important)

Deux modeles distincts, ne pas confondre :

- **ORBE Fusion V1 (petit)** : ~24 576 params, MoE SNN+langage, 3,6620 b/t.
  Fichier : `orbe_fusion.py`, `orbe_fusion_train2.py`.
- **Transformer de reference (grand)** : 327 064 params, Transformer causal,
  4,872 b/t (1,740 b/o Q8). Fichier : `transformer.py`.

La memoire N-gram (128 KiB, -16,8 % b/o) ameliore la prediction du prochain
token mais ne rend pas le modele conversationnel (confirme par test de
generation libre).

## 4. Architecture cible
SNN (contexte) -> world model (planificateur) -> garde déterministe -> LLM
(Transformer/PFor/Needle/TinyLM selon ressources) -> JEPA critique -> sortie.

Règles : world model = planificateur, jamais rédacteur ; SNN = contexte, jamais générateur ;
aucune action hors liste ; pas de contrôle direct des appels/HP/PTT/volume/connexion.

## 5. Candidats LLM
- PFor-180M (181 M, MoE+PLE, 9 tok/s, 44 Mo SD) — meilleur embarqué P4.
- Needle 2 (45 M, 1,87 tok/s, outils JSON) — spécialiste outils.
- TinyLM PLE (28,9 M, 9,5 tok/s) — texte rapide.
- Transformer propre (328 k, 1,74 b/o) — draft/speculative decoding.
- GRU (42 k, 2,29 b/o) — mode ultra-bas.
- RWKV (O(1) mémoire) — alternative au Transformer.

## 6. Fichiers clés
- `lang-fr/` : corpus.py, bpe.py, mlp_byte.py, gru_token.py, transformer.py,
  router.py, temporal.py, export_c.py, export_transformer.py, export_moe.py,
  distill.py, joint_train.py, speculative.py, finite_guard.py, corpus_dialogue.py,
  firmware_integration/, firmware_integration_standalone/, firmware_integration_p4/.
- Docs : README.md, INTEGRATION_PLAN.md, BLIND_SPOTS.md, JEPA_FUSION_PLAN.md,
  JOINT_WEIGHTS_PLAN.md, BEST_OF_WORLDS.md, LLM_COMPARISON.md, PFOR_INTEGRATION.md,
  MASTER_PLAN.md, MULTIBOOT.md, C6_ORBE.md, HELTEC_SETUP.md, RAPPORT_CONSOLIDE.md.

## 7. Prochaine action
Implémenter RWKV en NumPy, QAT Transformer INT4, speculative decoding, JEPA critique,
pruning+facteurs de rang sur le Transformer, valider l'environnement ESP-IDF.