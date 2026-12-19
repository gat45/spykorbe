# Optimisation materielle ORBE sur ESP32-P4

Date : 17 decembre 2026
Cible : LILYGO T-Display P4 (ESP32-P4, 32 Mo PSRAM, 16 Mo flash, MIPI DSI).

## 1. Hierarchie memoire

| Niveau | Memoire | Capacite | Usage |
|---|---|---:|---|
| L0 | Registres SIMD | - | Calcul W4A8 / accumulateurs |
| L1 | Cache materiel | - | Donnees immediatement reutilisees |
| L2 | SRAM interne | 768 Ko | Poids actifs, activations, kernels |
| L3 | PSRAM | 32 Mo | Modele complet, experts, cache KV |
| L4 | Flash | 16 Mo | Firmware, modele minimal, donnees fixes |
| L5 | MicroSD | Selon carte | Experts supplementaires, Engram, RAG |

Le modele V2 (17,70 Ko) tient entierement dans la SRAM (768 Ko). Il est
inutile de lire ses poids depuis la PSRAM a chaque token.

## 2. LP Core (20 MHz, 16 Ko SRAM)

- Petit SNN evenementiel pour surveillance basse consommation.
- Detection d'evenements, reveil des HP cores.
- Prediction du prochain expert MoE (experimental).
- Surveillance energetique (selon interfaces).
- Ne pas executer le Transformer complet sur le LP core.

## 3. DMA triple buffering

Pipeline cible : calcul et transferts simultanes.
- Pendant que le CPU calcule le token N, le DMA precharge les poids du token N+1.
- Triple buffer : calcul (buf0), prechargement (buf1), pret (buf2).
- Attention : le P4 n'a pas de coherence materielle complete entre CPU cache et DMA.
  Il faut invalider le cache apres chaque transfert DMA.

## 4. PIE/QACC SIMD

- GEMV W4A8, INT8 via esp-dl / esp-dsp.
- Attention : defaut de sauvegarde du registre PIE q3 lors des changements de
  tache (ESP-IDF 5.x). Limiter PIE a une tache proprietaire par coeur.
- Tester esp-dl et esp-nn avant de reecrire tous les kernels.

## 5. Budget PSRAM (32 Mo)

| Poste | Estimation |
|---|---:|
| LLM + PLE + Engram | 3,5 Mo |
| Activations et cache | 1,0 Mo |
| SNN et World Model | 0,5 Mo |
| Affichage et LVGL | 4,0 Mo |
| Audio, ASR et TTS | 8,0 Mo |
| Memoire et RAG | 3,0 Mo |
| Systeme et communications | 3,0 Mo |
| Reserve | 9,0 Mo |
| **Total** | **32,0 Mo** |

## 6. Benchmarks materiels (HW01-HW15)

| Test | Mesure |
|---|---|
| HW01 | SRAM lecture/ecriture |
| HW02 | PSRAM lecture/ecriture |
| HW03 | Flash lecture mappee |
| HW04 | MicroSD sequentielle et aleatoire |
| HW05 | Flash + PSRAM simultanees |
| HW06 | PSRAM + microSD simultanees |
| HW07 | Flash + PSRAM + microSD |
| HW08 | SIMD W4A8 monocoeur |
| HW09 | SIMD W4A8 bicœur |
| HW10 | Calcul + DMA simultanes |
| HW11 | SNN sur LP Core |
| HW12 | Impact ecran, audio, C6 |
| HW13 | Energie par token |
| HW14 | Prechargement predictif MoE |
| HW15 | MTP avec verification parallele |

## 7. SDMMC performance

| Mode | Debit brut theorique |
|---|---:|
| 1 bit, 20 MHz | 2,5 Mo/s |
| 4 bits, 20 MHz | 10 Mo/s |
| 4 bits, 40 MHz | 20 Mo/s |
| UHS-I SDR50 | 50 Mo/s |
| UHS-I SDR104 | 100 Mo/s |

Les modes UHS-I dependent du cablage, de l'alimentation, du controleur et de
la version ESP-IDF. Ne pas supposer la compatibilite.

## 8. Plan d'action

1. Implementer le runtime C avec triple buffering DMA.
2. Tester PIE/QACC sur P4 (esp-dl, esp-nn).
3. Mesurer HW01-HW15 sur le device reel.
4. Valider le SNN sur le LP Core.
5. Optimiser la tete de sortie (goulet principal).
6. Implementer le prechargement predictif (MoE).
7. Mesurer la latence avec tout actif (ecran, audio, C6).