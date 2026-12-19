# Rapport complet — Projet Recovery / Multiboot P4

Date : 17 decembre 2026
Projet : Recovery et multiboot pour ESP32-P4 (T-Display P4).
Cible : ESP32-P4 (32 Mo PSRAM, 16 Mo flash), ESP32-C6 companion.

## 1. Materiel
- LILYGO T-Display P4 : ESP32-P4 (RISC-V dual-core, 360-400 MHz), 32 Mo PSRAM (hex, 200 MHz), 16 Mo flash (120 MHz), MIPI DSI 4.05" (540x1168), ESP32-C6 (Wi-Fi 6, BLE 5.3, SDIO), SX1262 LoRa, SD card.
- ESP32-C6 : RISC-V 160 MHz, 512 Ko SRAM, 16 Ko LP SRAM, 32 Ko flash cache, Wi-Fi 6, BLE. Pas de NPU.

## 2. Danger critique : Launcher 3.1.0
Ne PAS lancer Launcher 3.1.0 non modifie depuis une partition OTA de DualMesh.
`partitionCrawler()` (src/partitioner.cpp:1042-1124) interprete le demarrage
depuis une partition OTA comme une mise a jour de lui-meme et tente :
1. Effacer la partition factory (DualMesh).
2. Copier Launcher vers factory.
3. Reparer la table des partitions.
4. Invalider la partition source.
La partition DualMesh factory (896 Ko) est trop petite pour Launcher (1,34 Mo).
Resultat : perte de DualMesh sans installation reussie.

## 3. Solution : Launcher modifie pour les tests
- Bloquer `partitionCrawler()` et les operations destructives.
- Autoriser : initialisation ecran, tactile, MicroSD, detection C6, Wi-Fi, consultation partitions (lecture seule).
- Tester chaque driver separement.

## 4. Partitions
### DualMesh actuel
| Nom | Type | Offset | Taille |
|---|---|---:|---:|
| nvs | data/nvs | 0x9000 | 24 Ko |
| otadata | data/ota | 0xF000 | 8 Ko |
| phy_init | data/phy | 0x11000 | 4 Ko |
| factory | app/factory | 0x20000 | 896 Ko |
| slot0 | app/ota_0 | 0x100000 | 10,75 Mo |
| meshtastic | app/ota_1 | 0xBC0000 | 3,625 Mo |
| mesh_nvs | data/nvs | 0xF60000 | 64 Ko |
| mesh_fs | data/spiffs | 0xF70000 | 576 Ko |

### Variante A : deux slots symetriques
| Zone | Debut | Fin | Taille |
|---|---:|---:|---:|
| Bootloader/NVS/otadata/reserves | 0x000000 | 0x020000 | 128 Ko |
| Recovery factory | 0x020000 | 0x120000 | 1 Mo |
| Meck / OTA_0 | 0x120000 | 0x820000 | 7 Mo |
| ORBE / OTA_1 | 0x820000 | 0xF20000 | 7 Mo |
| Donnees/reserves | 0xF20000 | 0x1000000 | 896 Ko |

### Variante B : un grand slot
| Zone | Debut | Fin | Taille |
|---|---:|---:|---:|
| Bootloader/NVS/otadata/reserves | 0x000000 | 0x020000 | 128 Ko |
| Recovery factory | 0x020000 | 0x120000 | 1 Mo |
| Application interchangeable | 0x120000 | 0xF20000 | 14 Mo |
| Donnees/reserves | 0xF20000 | 0x1000000 | 896 Ko |

### Partitions pour les poids (pattern Meck-P4)
```
nvs,      data, nvs,     ,         0x6000,
phy_init, data, phy,     ,         0x1000,
factory,  app,  factory, ,         10M,
model,    data, spiffs,   ,         5168K,
```

## 5. Probleme Wi-Fi/BLE (Meck-P4)
Meck-P4 0.9.2 epingle ESP-Hosted 2.0.17. Wi-Fi et BLE sont mutuellement
exclusifs dans le code (meck_app.cpp:355-485).

Solution : porter la couche de communication de Wadamesh (ESP-Hosted 2.12.3)
vers Meck-P4 pour supporter Wi-Fi + BLE simultanement.

## 6. Architecture C6 recommandee
- ESP-Hosted 2.12.3 (Wi-Fi 6 + BLE 5.3) + canal custom SDIO.
- Un seul firmware C6 permanent, pas de reflashage lors du multiboot.
- Meck-P4 et agent SNN/LLM partagent le meme C6.
- Micro-SNN sur le C6 (7,3 Ko, fits dans 512 Ko SRAM).
- Coeur LP (20 MHz, 16 Ko) pour mini-SNN surveillance (experimental).

## 7. SNN sur le C6 — faisabilite
- SNN ORBE : 300 cellules, 7 296 octets (+ 6 000 o etats) = ~13,3 Ko.
- SRAM C6 : 512 Ko (moins ESP-IDF, radio, FreeRTOS, buffers SDIO).
- Budget realiste : ~100-200 Ko disponibles pour le SNN.
- Le SNN tient largement. Quantification adaptative (INT4/8/16).

## 8. Canal de donnees personnalise (ESP-Hosted 2.12.3)
```c
esp_hosted_send_custom_data(data, length);
esp_hosted_register_rx_callback_custom_data(my_callback);
```
Fonctionne sur SDIO. Permet d'echanger etats neuronaux, stats Wi-Fi/BLE,
evenements necessitant l'intervention du LLM.

## 9. Optimisations du C6
| Parametre | Optimisation |
|---|---|
| Frequence SDIO | Tester 20/40/50 MHz selon stabilite |
| Largeur SDIO | 4 bits |
| Files TX/RX | Ajuster selon SRAM |
| Buffers DMA | Preserver |
| Priorite FreeRTOS SNN | Inferieure aux taches radio |
| Frequence SNN | 10-20 Hz |
| Telemetrie IA | Regrouper les evenements |
| Memoire | Eviter les allocations repetitives |

Debits SDIO theoriques : 20 MHz = 10 Mo/s, 40 MHz = 20 Mo/s, 50 MHz = 25 Mo/s.

## 10. Architecture finale
```
Launcher 3.1.0 (modifie)
├── Meck-P4 0.9.2 (MeshCore, GPS, LoRa, Wi-Fi/BLE)
├── Agent SNN/LLM (inference, memoire, capteurs)
└── MicroSD (modeles, poids, sauvegardes)

Couche commune P4/C6 : ESP-Hosted 2.12.3 + NimBLE + Wi-Fi Remote
ESP32-C6 permanent : un seul firmware, pas de reflashage
```

## 11. Plan de validation
- T01 : Launcher modifie demarre sans toucher DualMesh.
- T02 : empreinte factory et table inchangees.
- T03 : PSRAM 32 Mo detecte + test memoire.
- T04 : C6 Wi-Fi operationnel sans reflashage.
- T05 : Meck-P4 demarre (GPS, LoRa, messagerie).
- T06 : Agent charge les poids et execute SNN/LLM.
- T07 : 100 redemarrages alternes sans blocage.
- T08 : NVS conserve les reglages des deux firmwares.
- T09 : agent local fonctionne meme si C6 en panne.

## 12. Risques
- R1 : incompatibilite Hosted 2.0.17 / 2.12.3 (probabilite elevee, impact critique).
- R2 : saturation SRAM C6 (probabilite moyenne, impact eleve).
- R3 : ralentissement Wi-Fi/BLE par le SNN (probabilite moyenne, impact moyen).
- R4 : perte de precision neuronale (probabilite moyenne, impact moyen).
- R5 : ecrasement des partitions P4 (probabilite elevee si mal fait).
- R6 : Bluetooth Classic audio impossible (certain). Solution : module externe.
- R7 : coexistence Wi-Fi/BLE (probabilite faible, impact moyen).
- R8 : coeur LP (probabilite elevee, impact faible).
- R9 : entraînement non reproductible (probabilite elevee).
- R10 : compatibilite des versions Hosted (probabilite elevee, impact critique).

## 13. Budget memoire agent
| Composant | PSRAM estimee |
|---|---:|
| LLM compact | 13-16 Mo |
| Activations et contexte | 3-6 Mo |
| SNN | 0,1-2 Mo |
| Interface graphique | 2-4 Mo |
| Memoire de l'agent | 1-2 Mo |
| **Total** | **19,1-30 Mo** |

## 14. Sources
- https://github.com/pelgraine/Meck-P4
- https://github.com/bmorcelli/Launcher
- https://github.com/ALLFATHER-BV/wadamesh
- https://github.com/espressif/esp-hosted-mcu
- https://github.com/gat45/p4 (analyses JARVIX-TRAIL)
- gat45/muse-spyke-orbe (SNN ORBE)