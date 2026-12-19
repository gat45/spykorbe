# Multiboot P4 — Meck-P4 + Agent SNN/LLM

Synthese des recherches (JARVIX-TRAIL, Meck-P4, DualMesh, Wadamesh, Launcher).

## 1. Danger critique : Launcher 3.1.0 officiel
Ne PAS lancer Launcher 3.1.0 non modifie depuis une partition OTA de DualMesh.
`partitionCrawler()` (src/partitioner.cpp:1042-1123) interprete le demarrage
depuis une partition OTA comme une mise a jour de lui-meme et tente :
1. Effacer la partition factory (DualMesh).
2. Copier Launcher vers factory.
3. Reparer la table des partitions.
4. Supprimer l'ancienne application OTA.
5. Redemarrer.
La partition DualMesh factory (896 Ko) est trop petite pour Launcher (1,34 Mo).
Resultat : perte de DualMesh sans installation reussie.

## 2. Solution : Launcher modifie pour les tests
- Bloquer `partitionCrawler()` et les operations destructives.
- Autoriser : initialisation ecran, tactile, MicroSD, detection C6, Wi-Fi,
  consultation partitions (lecture seule).
- Tester chaque driver separement (T01-T08).

## 3. Partitions recommandees (Launcher 3.1.0)
```
nvs,      data, nvs,     ,         0x6000,
phy_init, data, phy,     ,         0x1000,
factory,  app,  factory, ,         10M,        (Meck-P4 0.9.2, 8.06 Mo)
model,    data, spiffs,   ,         5168K,      (poids LLM)
# slot agent IA : disponible selon l'espace
```
Estimations : System 1.63 Mo, Meck-P4 8.06 Mo, Agent IA ~6.31 Mo disponible.

## 4. Probleme Bluetooth / Wi-Fi
Meck-P4 0.9.2 epingle ESP-Hosted 2.0.17. Wi-Fi et BLE sont mutuellement
exclusifs dans le code (meck_app.cpp:355-485).

Solution : porter la couche de communication de Wadamesh (ESP-Hosted 2.12.3)
vers Meck-P4 pour supporter Wi-Fi + BLE simultanement.

## 5. Architecture C6 recommandee
- Firmware C6 commun : ESP-Hosted 2.12.3 (Wi-Fi + BLE).
- Un seul firmware C6 permanent, pas de reflashage lors du multiboot.
- Meck-P4 et agent SNN/LLM partagent le meme C6.
- ESP-Hosted prend en charge P4+C6 via SDIO.

## 6. Plan de validation
- T01 : Launcher modifie demarre sans toucher DualMesh.
- T02 : empreinte factory et table inchangees.
- T03 : PSRAM 32 Mo detecte + test memoire.
- T04 : C6 Wi-Fi operationnel sans reflashage.
- T05 : Meck-P4 demarre (GPS, LoRa, messagerie).
- T06 : Agent charge les poids et execute SNN/LLM.
- T07 : 100 redemarrages alternes sans blocage.
- T08 : NVS conserve les reglages des deux firmwares.
- T09 : agent local fonctionne meme si C6 en panne.

## 7. Architecture finale
```
Launcher 3.1.0 (modifie)
├── Meck-P4 0.9.2 (MeshCore, GPS, LoRa, Wi-Fi/BLE)
├── Agent SNN/LLM (inférence locale, memoire, capteurs)
└── MicroSD (modeles LLM, poids SNN, sauvegardes)

Couche commune P4/C6 : ESP-Hosted 2.12.3 + NimBLE + Wi-Fi Remote
ESP32-C6 permanent : un seul firmware, pas de reflashage
```

## 8. Budget memoire agent
| Composant | PSRAM estimee |
|---|---:|
| LLM compact | 13-16 Mo |
| Activations et contexte | 3-6 Mo |
| SNN | 0,1-2 Mo |
| Interface graphique | 2-4 Mo |
| Memoire de l'agent | 1-2 Mo |
| **Total** | **19,1-30 Mo** |

## 9. Sources
- https://github.com/pelgraine/Meck-P4
- https://github.com/bmorcelli/Launcher
- https://github.com/ALLFATHER-BV/wadamesh
- https://github.com/espressif/esp-hosted-mcu
- gat45/p4 (analyses JARVIX-TRAIL)