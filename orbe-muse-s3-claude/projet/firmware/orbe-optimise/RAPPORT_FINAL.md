# Rapport final — Projet ORBE

Date : 18 decembre 2026

## Chemin complet du projet

Racine : H:\memllm\muse-spyke-orbe-claude\firmware\orbe-optimise\

### Code (lang-fr/)
H:\memllm\muse-spyke-orbe-claude\firmware\orbe-optimise\lang-fr\
  corpus.py, corpus_full.py, corpus_dialogue.py
  bpe.py, finite_guard.py, agent_personality.py
  mlp_byte.py, gru_token.py, transformer.py
  router.py, temporal.py
  orbe_fusion.py, orbe_fusion_train.py, orbe_fusion_train2.py
  orbe_v2.py, orbe_v2_train.py
  orbe_v3.py, orbe_v3_train.py
  jepa_encoder.py, distill.py, joint_train.py, speculative.py
  export_c.py, export_transformer.py, export_moe.py
  run_bench.py, perf_summary.py, pytest.ini
  tests/ (27 tests), tests/c/ (4 harnais C)
  firmware_integration/, firmware_integration_standalone/, firmware_integration_p4/

### Documents
H:\memllm\muse-spyke-orbe-claude\firmware\orbe-optimise\
  RAPPORT_ORBE.md, RAPPORT_RECOVERY.md, RAPPORT_CONSOLIDE.md
  BLIND_SPOTS.md, INTEGRATION_PLAN.md, JEPA_FUSION_PLAN.md
  JOINT_WEIGHTS_PLAN.md, BEST_OF_WORLDS.md, LLM_COMPARISON.md
  PFOR_INTEGRATION.md, MASTER_PLAN.md, MULTIBOOT.md, C6_ORBE.md
  HELTEC_SETUP.md, RECOVERY_FULL.md, PERFORMANCE_REPORT.md
  ORBE_V2_IMPROVEMENT.md, N_GRAM_ENGRAM.md, HARDWARE_OPTIMIZATION.md
  JEPA_ORBE_PLAN.md, JEPA_FRENCH.md, MOE_PLAN.md, IMPROVEMENT_PLAN.md
  CHECKPOINT.md, BUILD_STATUS.md, RAPPORT_FINAL.md

### Git
- memellm (prive) : https://github.com/gat45/memellm (commit 439dae2..f5a2393)
- gat45/p4 (public) : https://github.com/gat45/p4 (commit 5525a58)

## Resultats cles

| Modele | Params | Metrique | Valeur |
|---|---:|---|---:|
| MLP | 25 600 | b/o FP32 | 2,578 |
| MLP Q4 (bloc+QAT) | 25 600 | b/o | 2,586 |
| GRU | 42 640 | b/o Q8 | 2,291 |
| Transformer | 327 840 | b/o Q8 | 1,740 |
| ORBE Fusion V1 | 24 576 | b/t | 3,6620 |
| ORBE Fusion V2 | 33 152 | b/t | 3,0711 (4 ep) |
| ORBE V3 | 33 673 | b/t | 3,4737 |
| ORBE V2 Verified | 26 240 | b/t Q4 | 3,0510 |
| Dialogue | 101 376 | b/t | 5,2677 |
| Routeur | — | intentions | 21/24 |
| Memoire temporelle | 1 446 | justes/1200 | 1 181-1 200 |
| N-gram | 18 902 | b/o mix .5 | 1,927 |

## Tests
- 34 pytest passent.
- Banc complet : ~51-56 s, code 0.
- Export C : MLP 32/32, GRU 16/16, Transformer 26/26.

## Blocage technique
- ESP-IDF non installe dans WSL2 (toolchains manquantes).
- Pas de device USB attache.
- Build minimal ESP-IDF reussi (bootloader + partition table).
- Build avec poids : DRAM overflow (7488 octets) — poids en DRAM au lieu de flash.

## Prochaines actions
1. Installer ESP-IDF 5.4+ (idf_tools install).
2. Charger les poids depuis la flash (mmap) au lieu de les embarquer.
3. Compiler et flasher sur T-Display P4.
4. Mesurer latence, RAM, tokens/s.
5. Porter Wadamesh pour Wi-Fi/BLE.
6. Ajouter le SNN sur le C6.