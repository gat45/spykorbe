# Checkpoint — ORBE projet

Date : 17 decembre 2026

## Etat actuel

### Code (PC, lang-fr)
- MLP (25 600 p) : 2,578 b/o FP32, 2,586 b/o Q4, export C 32/32.
- GRU (42 640 p) : 5,111 b/t, 2,291 b/o Q8, export C 16/16.
- Transformer (327 840 p) : 4,872 b/t (1,740 b/o Q8), export C 26/26.
- ORBE Fusion V1 (24 576 p) : 3,6620 b/t, 28,36 % top-1.
- ORBE Fusion V2 (33 152 p) : 3,0711 b/t, 37,85 % top-1 (4 ep).
- ORBE V3 (33 673 p) : 3,4737 b/t, 32,31 % top-1.
- ORBE V2 Verified (26 240 p) : 3,0510 b/t, 38,27 % top-1.
- Dialogue (101 376 p) : 5,2677 b/t (CATIE).
- Routeur : 21/24 intentions.
- Memoire temporelle : 1 446 p.
- N-gram lookup : 18 902 entrees, 128 KiB.
- Agent personnalite : prefix de prompt.
- JEPA encodeur : 32 768 p.
- Tests : 34 passed.
- Banc complet : ~51-56 s, code 0.

### Firmware (C, standalone)
- firmware_integration_standalone/ : main.c, world_guard.h, lang_model.h/c, partitions.csv.
- firmware_integration_p4/ : main.c, lang_model.h/c, finite_guard.h, agent_personality.h, transformer_step.c, transformer_q8.h, transformer_vectors.h, sdkconfig.defaults, partitions.csv.
- SNN (cortex.h) : 200 cellules, 7,3 Ko.
- World guard : heap/DMA/PSRAM.
- Finite guard : NaN/Inf, bornes.
- Agent personality : prompt prefix.

### Docs (20+ fichiers)
- RAPPORT_ORBE.md, RAPPORT_RECOVERY.md, RAPPORT_CONSOLIDE.md, BLIND_SPOTS.md.
- INTEGRATION_PLAN.md, JEPA_FUSION_PLAN.md, JOINT_WEIGHTS_PLAN.md, BEST_OF_WORLDS.md.
- LLM_COMPARISON.md, PFOR_INTEGRATION.md, MASTER_PLAN.md, MULTIBOOT.md.
- C6_ORBE.md, HELTEC_SETUP.md, RECOVERY_FULL.md, PERFORMANCE_REPORT.md.
- ORBE_V2_IMPROVEMENT.md, N_GRAM_ENGRAM.md, HARDWARE_OPTIMIZATION.md.
- JEPA_ORBE_PLAN.md, JEPA_FRENCH.md, MOE_PLAN.md, IMPROVEMENT_PLAN.md.
- CHECKPOINT.md.

### Git
- memellm (prive) : dernier commit 4d375f6..e058f97..51029df..e9cc75f..a9a49c2..ec76f42..83b5e58..4d375f6..25ce75f..e058f97..51029df..e9cc75f..a9a49c2..ec76f42.
- gat45/p4 (public) : commit 5525a58.

## Blocage technique
- ESP-IDF non installe dans WSL2 (toolchains manquantes).
- Pas de device USB attache (usbipd non configure).
- Pas de build ESP-IDF ni flash possible.

## Prochaines actions (par priorite)
1. Installer ESP-IDF 5.4+ dans WSL2 (idf_tools install).
2. Compiler le squelette standalone sur ESP32-P4.
3. Flasher et mesurer (latence, RAM, tokens/s).
4. Porter Wadamesh (ESP-Hosted 2.12.3) pour Wi-Fi/BLE.
5. Ajouter le SNN sur le C6 (micro-SNN, 7,3 Ko).
6. Valider T01-T09.
7. Entraîner avec plus de donnees (French Instruct, SmolLM3).
8. Implementer JEPA critique.
9. Implementer RWKV.
10. Distillation Transformer -> GRU.

## Fichiers cles
- lang-fr/ : corpus.py, bpe.py, mlp_byte.py, gru_token.py, transformer.py, router.py, temporal.py, export_c.py, export_transformer.py, export_moe.py, distill.py, joint_train.py, speculative.py, finite_guard.py, corpus_dialogue.py, orbe_fusion.py, orbe_fusion_train.py, orbe_fusion_train2.py, orbe_v2.py, orbe_v2_train.py, orbe_v3.py, orbe_v3_train.py, jepa_encoder.py, agent_personality.py, perf_summary.py.
- tests/ : 34 tests (pytest).
- firmware_integration/ : Muse.
- firmware_integration_standalone/ : sans Muse.
- firmware_integration_p4/ : T-Display P4.

## Git
- memellm (prive) : dernier commit 4d375f6..e058f97..51029df..e9cc75f..a9a49c2..ec76f42.
- gat45/p4 (public) : commit 5525a58.