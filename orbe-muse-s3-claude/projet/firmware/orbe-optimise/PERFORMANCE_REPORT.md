# Rapport de performance — ORBE

Date : 17 decembre 2026

## 1. Modeles de langage (PC)

| Modele | Params | Metrique | Valeur | Taille | Export C |
|---|---:|---|---:|---:|---|
| MLP par octet | 25 600 | b/o FP32 | 2,578 | 25,6 Ko Q8 | 32/32 |
| MLP Q4 (bloc+QAT) | 25 600 | b/o | 2,586 | 12,8 Ko Q4 | — |
| GRU BPE | 42 640 | b/o Q8 | 2,291 | 42,7 Ko Q8 | 16/16 |
| Transformer | 327 840 | b/o Q8 | 1,740 | 332 Ko Q8 | 26/26 |
| ORBE Fusion V1 (MoE) | 24 576 | b/t | 3,505 | 90 Ko | — |
| ORBE Fusion V2 (MoE+PLE) | 33 152 | b/t | 3,071 (4 ep) | 107 Ko | — |
| Dialogue (CATIE) | 101 376 | b/t | 5,268 | 67 Ko | — |
| Routeur | — | intentions | 21/24 | 25,5 Ko | — |

## 2. Memoire temporelle (1 446 params)

| Modele | 8 tours | 16 tours |
|---|---|---|
| Regle exacte | 1 200/1 200 | 1 200/1 200 |
| tanh | 1 199/1 200 | 1 181/1 200 |
| SNN LIF | 1 161/1 200 | 1 049/1 200 |
| tanh mixte | 1 198/1 200 | 1 200/1 200 |
| SNN mixte | 1 148/1 200 | 1 121/1 200 |

## 3. Memoire N-gram (18 902 entrees, 128 KiB)

| Table | Couverture | b/o mix .5 | top1 mix .5 |
|---|---:|---:|---:|
| 4096 | 41,15 % | 2,059 | 27,82 % |
| 8192 | 48,32 % | 1,988 | 30,90 % |
| 16384 | 53,75 % | 1,927 | 33,46 % |

Parite C/Python : 195 552/195 552.

## 4. MTP (Multi-Token Prediction)

- Second token top1 : 21,75 %
- Greedy acceptance : 39,84 % (408/1 024)
- Extra head MAC : 8 832 (vs 8 320 target)
- Parametres supplementaires : 512 (320 o Q4)

## 5. W4A8 (tete de sortie)

- Speedup : 1,71x (490,08 -> 286,17 us)
- Argmax conserve : 99,72 % (1 085/1 088)
- Max erreur logits : 0,0588

## 6. Quantification

| Methode | MLP Q4 | MLP Q2 | Transformer INT4 |
|---|---:|---:|---:|
| Per-tenseur | 2,8639 b/o | 7,7236 b/o | — |
| Par bloc (32) | 2,6489 b/o | 5,5812 b/o | 4,7445 b/t |
| QAT (bloc) | 2,5861 b/o | — | 4,2293 b/t |

## 7. Consommation (estimee)

| Composant | Taille | Lieu |
|---|---:|---|
| SNN (200 cellules) | 7,3 Ko | PSRAM/flash |
| World model | 2,2 Ko | PSRAM/NVS |
| MLP Q8 | 25,6 Ko | flash/PSRAM |
| GRU Q8 | 42,7 Ko | flash/PSRAM |
| Transformer Q8 | 332 Ko | flash/PSRAM |
| ORBE Fusion V2 | 107 Ko | flash/PSRAM |
| Cache KV | 147 Ko | PSRAM |
| N-gram (128 KiB) | 128 Ko | flash/PSRAM |
| Audio capture | 96 Ko | RAM |
| **Total modeles** | ~720 Ko | flash/PSRAM |
| **Budget PSRAM (P4)** | 32 Mo | — |

## 8. Tests

- 27 pytest passent (8,63-27,28 s).
- 2 harnais C compilés/exécutés (MLP, GRU).
- 1 runtime C ORBE V2 (reset, NaN, bounds, overflow, replay, context=9060).
- Banc complet : ~51-56 s, code 0.

## 9. Ce qui reste a mesurer (hardware)

- Latence decode sur P4 (objectif < 200 ms/token).
- RAM maximale (heap, bloc DMA, PSRAM).
- Tokens/s sur P4 (objectif 10-15 optimise, 5 avec tout actif).
- Coexistence SNN + LLM + ecran + audio (A/B/A/B).
- Gain cognitif sur 3 sessions reservees.