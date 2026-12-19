# Rapport détaillé — Projet Recovery / Multiboot P4

Date : 17 decembre 2026
Projet : Recovery et multiboot pour ESP32-P4 (T-Display P4).
Cible : ESP32-P4 (32 Mo PSRAM, 16 Mo flash), ESP32-C6 companion.

## 1. Ce que fait le projet

### Recovery (DualMesh pelgraine)
- Recovery permanent sur partition factory.
- Installation de firmwares depuis microSD (BIN).
- Interface tactile LVGL.
- Retour au Recovery via bootloader ESP-IDF.
- Testé : Meck-P4 v0.7.1 (6,23 Mo), WadaMesh beta 53 (3,21 Mo).

### Multiboot
- Launcher 3.1.0 : partitions dynamiques, installation réseau, gestion NVS.
- DualMesh : deux slots (MeshCore + Meshtastic), scheduler radio.
- Meck-P4 : MeshCore + GPS + LoRa + Wi-Fi/BLE sur ESP32-P4.

### Communication P4 ↔ C6
- ESP-Hosted (SDIO) pour Wi-Fi 6 + BLE 5.3.
- Canal de données personnalisées (ESP-Hosted 2.12.3) pour échange binaire.
- C6 : RISC-V 160 MHz, 512 Ko SRAM, 16 Ko LP SRAM, Wi-Fi 6, BLE.

### Audio
- ES8311 codec (I2S), Opus (16-32 kbps), VAD/WakeNet.
- AFE (acquisition I2S), capture + fetch tasks.

### Partitions
- partitions_model.csv : nvs, phy_init, factory, model (5168K SPIFFS).
- DualMesh : system 1,63 Mo, Meck-P4 10,75 Mo, agent 3,625 Mo.
- Launcher : system 1,63 Mo, Meck-P4 8,06 Mo, disponible 6,31 Mo.

## 2. Ce qu'il ne fait pas
- Pas de build ESP-IDF ni flash réalisés.
- Pas de test physique du Launcher modifié.
- Pas de validation de la coexistence Wi-Fi/BLE avec ESP-Hosted 2.12.3.
- Pas de portage de Wadamesh vers Meck-P4.
- Pas de test du canal personnalisé SDIO avec le SNN.
- Pas de validation du coeur LP pour le mini-SNN.
- Pas de test de 100 redémarrages alternés.
- Pas de mesure de latence SDIO sous charge.

## 3. Risques identifiés
- R1 : Launcher 3.1.0 `partitionCrawler()` peut détruire DualMesh (probabilité élevée, impact critique). Solution : bloquer la fonction.
- R2 : incompatibilité Hosted 2.0.17 / 2.12.3 (probabilité élevée, impact critique). Solution : migration incrémentale.
- R3 : saturation SRAM C6 (probabilité moyenne, impact élevé). Solution : budget strict, allocation statique.
- R4 : ralentissement Wi-Fi/BLE par le SNN (probabilité moyenne, impact moyen). Solution : priorités FreeRTOS, temps borné.
- R5 : écrasement des partitions P4 (probabilité élevée si mal fait). Solution : sauvegarder la table, tester sur copie.
- R6 : Bluetooth Classic audio impossible (certain). Solution : module externe ou P4 direct (I2S + ES8311).
- R7 : coexistence Wi-Fi/BLE (probabilité faible, impact moyen). Solution : conserver les mécanismes Espressif.
- R8 : coeur LP (probabilité élevée, impact faible). Solution : expérimental, à valider.
- R9 : entraînement non reproductible (probabilité élevée). Solution : utiliser les poids pré-entraînés.
- R10 : compatibilité des versions Hosted (probabilité élevée, impact critique). Solution : figer ESP-Hosted 2.12.3.

## 4. Ce qu'il devrait faire
1. Corriger Launcher (bloquer partitionCrawler, sauvegarder table).
2. Migrer Meck-P4 vers ESP-Hosted 2.12.3 (Wi-Fi d'abord, BLE ensuite).
3. Tester le canal personnalisé SDIO (données sans corruption).
4. Ajouter le SNN ORBE sur le C6 (inference stable).
5. Valider la coexistence Wi-Fi + BLE + SNN.
6. Exploiter le coeur LP (mini-SNN surveillance).
7. Mesurer la latence SDIO sous charge.
8. Tester 100 redémarrages alternés.

## 5. Architecture cible
```
Launcher 3.1.0 (modifié)
├── Meck-P4 0.9.2 (MeshCore, GPS, LoRa, Wi-Fi/BLE)
├── Agent SNN/LLM (inférence, mémoire, capteurs)
└── MicroSD (modèles, poids, sauvegardes)

Couche commune P4/C6 : ESP-Hosted 2.12.3 + NimBLE + Wi-Fi Remote
ESP32-C6 permanent : un seul firmware, pas de reflashage
```

## 6. Fichiers clés
- `MULTIBOOT.md` : plan multiboot, partitions, validation.
- `C6_ORBE.md` : architecture C6, SNN, canal SDIO, risques.
- `HELTEC_SETUP.md` : setup WSL2, ESP-IDF, partitions_model.csv.
- `firmware_integration_standalone/` : squelette firmware sans Muse.
- `firmware_integration_p4/` : squelette firmware pour T-Display P4.

## 7. Prochaine action
1. Installer ESP-IDF 5.4+ dans WSL2.
2. Compiler le squelette standalone sur ESP32-P4.
3. Flasher et tester (T01-T09).
4. Migrer Meck-P4 vers ESP-Hosted 2.12.3.
5. Ajouter le SNN sur le C6.