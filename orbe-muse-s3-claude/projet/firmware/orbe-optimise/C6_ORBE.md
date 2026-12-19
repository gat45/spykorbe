# ORBE sur le coprocesseur ESP32-C6

Synthese des recherches (JARVIX-TRAIL, Meck-P4, Wadamesh, ESP-Hosted).

## 1. Pourquoi le C6

Le C6 (RISC-V 160 MHz, 512 Ko SRAM, 16 Ko LP SRAM, Wi-Fi 6, BLE) peut
heberger un micro-SNN autonome pour :
- Analyse RSSI Wi-Fi/BLE et prediction de perte de connexion.
- Detection d'anomalies reseau.
- Gestion intelligente du trafic applicatif.
- Petit SNN evenementiel sur le coeur LP (surveillance basse consommation).

Le P4 garde le LLM, la memoire semantique et l'agent de decision complexe.

## 2. SNN sur le C6 — faisabilite

- SNN ORBE : 300 cellules, 7 296 octets (+ 6 000 o etats) = ~13,3 Ko.
- SRAM C6 : 512 Ko (moins ESP-IDF, radio, FreeRTOS, buffers SDIO).
- Budget realiste : ~100-200 Ko disponibles pour le SNN.
- Le SNN tient largement. Quantification adaptative (INT4/8/16) deja dans cortex.h.

## 3. Canal de donnees personnalise (ESP-Hosted 2.12.3)

```c
esp_hosted_send_custom_data(data, length);
esp_hosted_register_rx_callback_custom_data(my_callback);
```

Fonctionne sur SDIO. Permet d'echanger :
- Entrees sensorielles du SNN (RSSI, latence, retransmissions).
- Etats neuronaux et resultats d'inference.
- Statistiques Wi-Fi/BLE.
- Evenements necessitant l'intervention du LLM.
- Configurations du petit reseau neuronal.

Pas besoin d'inventer un nouveau protocole SDIO.

## 4. Architecture recommandee

```
ESP32-P4 (32 Mo PSRAM)
├── Launcher 3.1.0 (modifie)
├── Meck-P4 0.9.2 (MeshCore, GPS, LoRa, Wi-Fi/BLE)
├── Agent SNN/LLM (inference, memoire, capteurs)
├── MicroSD (modeles, poids, sauvegardes)
└── SNN principal (200 cellules, cortex.h)

ESP32-C6 (512 Ko SRAM)
├── ESP-Hosted 2.12.3 (Wi-Fi 6 + BLE 5.3)
├── Micro-SNN autonome (analyse reseau, prediction)
├── Coeur LP : mini-SNN evenementiel (surveillance)
└── Canal custom SDIO -> P4
```

## 5. Probleme Wi-Fi/BLE (Meck-P4)

Meck-P4 0.9.2 epingle ESP-Hosted 2.0.17. Wi-Fi et BLE sont mutuellement
exclusifs dans le code (meck_app.cpp:355-485).

Solution : porter la couche de communication de Wadamesh (ESP-Hosted 2.12.3)
vers Meck-P4 :
- SerialC6WiFiInterface.cpp : remplacer AT par ESP-WiFi-Remote.
- SerialC6BLEInterface.cpp : porter vers NimBLE.
- SerialNimBLEInterface.cpp : conserver.
- MeckWebFetch.cpp : utiliser esp_http_client.
- meck_app.cpp : supprimer l'exclusion Wi-Fi/BLE.
- idf_component.yml : migrer vers Hosted 2.12.3.

## 6. Wadamesh — meilleure base

- ESP-Hosted 2.12.3 + NimBLE + Wi-Fi Remote.
- Reset materiel du C6 via XL9535.
- Protection contre les bootloops C6.
- Initialisation Wi-Fi/BLE a la demande.
- Transport MeshCore multicanal.

Sources : https://github.com/ALLFATHER-BV/wadamesh

## 6b. Contexte reseau (sans reflash C6)

Le C6 expose deja des donnees via le firmware stock (Hosted ou AT).
Le P4 peut les recuperer sans reflash :

| Signal | Acquisition | Statut |
|---|---|---|
| RSSI Wi-Fi, AP, canal | RPC Hosted/driver ou cache AT | expose en code, a verifier sur carte |
| Etat Wi-Fi, evenements IP | backend deja initialise | a relier |
| Etat BLE, RSSI lien | evenements GAP/host BLE | a verifier |
| RTT/pertes/jitter/ACK | horodatage trafic applicatif P4 | calcul P4 |
| File trafic et debit | instrumentation locale de l'agent P4 | calcul P4 |
| Batterie | jauge P4 | calcul P4 |

Echantillon normalise + masque, donnees perimees invalides. RSSI est signal,
pas preuve de qualite. Combiner RTT, perte, file et charge BLE.

Pas de scan continu, pas de trafic de sondage agressif (1 Hz initial via cache).
Prioriser temps reel/mesh/voix/HCI. Ordonnancer seulement trafic applicatif
optionnel, grouper telemetrie, precharger modeles/knowledge en periode libre,
circuit breaker et reprise avec hysteresis, pause notifications non critiques.

Mode hors ligne demeure complet. Pas de reglage automatique RF, puissance,
canal, scan, Wi-Fi PS, reset, NVS. Tests modems PS uniquement manuels apres
baseline. Conserver arbitrage RF Espressif.

Interface reseau V1 : 8 signaux + 8 masques, 48 octets/sample, 64 features,
12 etat policy sur host. Test deterministe de flux facultatif, hysteresis
3 bons/2 mauvais. Prototype : p4_c6/net_context.{h,c} (dans gat45/p4).

## 6c. Exploitation du coeur LP

LP Core RISC-V (20 MHz, 16 Ko SRAM) :
- Petit SNN evenementiel pour surveillance basse consommation.
- Detection d'evenements, reveil des HP cores.
- Prediction du prochain expert MoE (experimental).
- Surveillance energetique (selon interfaces).
- Inférence Transformer complete : deconseille.
- Lecture directe microSD : non retenue.

## 7. Optimisations du C6

| Parametre | Optimisation |
|---|---|
| Frequence SDIO | Tester 20/40/50 MHz selon stabilite |
| Largeur SDIO | 4 bits |
| Files TX/RX | Ajuster selon SRAM |
| Buffers DMA | Preserver (ne pas reduire) |
| Priorite FreeRTOS SNN | Inferieure aux taches radio |
| Frequence SNN | 10-20 Hz au depart |
| Telemetrie IA | Regrouper les evenements |
| Memoire | Eviter les allocations repetitives |
| Coexistence Wi-Fi/BLE | Conserver les mecanismes Espressif |

Debits SDIO theoriques : 20 MHz = 10 Mo/s, 40 MHz = 20 Mo/s, 50 MHz = 25 Mo/s.

## 8. Exploitation du coeur LP

- Coeur LP : 20 MHz, 16 Ko SRAM dediee.
- Possibilite : mini-SNN evenementiel sur le coeur LP pour surveillance
  basse consommation, reveil du coeur HP uniquement si necessaire.
- Experimental : acces aux statistiques radio depuis le coeur LP non etabli.

## 9. Plan de validation

- P0 : identifier le firmware C6 actuel.
- P1 : migrer Meck vers Hosted commun (Wi-Fi + BLE fonctionnels).
- P2 : tester Launcher corrigé (100 changements sans erreur).
- P3 : tester le canal personnalisé SDIO (donnees sans corruption).
- P4 : ajouter le SNN ORBE (inference stable).
- P5 : quantification adaptative (perte max 1 point).
- P6 : charge simultanee IA + Wi-Fi + BLE (perte debite Wi-Fi < 5 %).
- P7 : benchmark MemeLLM sur P4 (regression tok/s < 5 %).
- P8 : test Bluetooth prolonge (aucune deconnexion).
- P9 : exploitation du coeur LP (gain energetique mesure).

## 10. Risques

- Incompatibilite Hosted 2.0.17 / 2.12.3 (eleve) — aligner les versions.
- Conflit AT / Hosted (eleve) — migrer les fonctions AT.
- Saturation SRAM C6 (moyen) — budget strict.
- Ralentissement Wi-Fi/BLE par le SNN (moyen) — priorites et temps bornes.
- Perte de precision neuronale (moyen) — comparaison avec reference.
- Ecrasement des partitions P4 (eleve) — corriger Launcher + sauvegarder.
- Bluetooth Classic audio (impossible nativement) — controleur externe necessaire.
- Coexistence Wi-Fi/BLE : partage temporel de la radio 2.4 GHz.

## 10b. Analyse détaillée des risques

### R1 — Incompatibilité Hosted 2.0.17 / 2.12.3 (Probabilité: élevée, Impact: critique)
- Meck-P4 0.9.2 épingle Hosted 2.0.17 avec des fonctions AT custom.
- Wadamesh utilise Hosted 2.12.3 avec ESP-WiFi-Remote.
- Les signatures API ont changé entre les versions.
- **Mitigation** : migrer progressivement (Wi-Fi d'abord, BLE ensuite), tester chaque étape, garder un rollback.

### R2 — Saturation SRAM C6 (Probabilité: moyenne, Impact: élevé)
- 512 Ko SRAM, dont ~300-400 Ko utilisés par ESP-IDF + radio + FreeRTOS.
- SNN 7,3 Ko + buffers SDIO + canal custom = ~20-50 Ko.
- **Mitigation** : budget mémoire strict, allocation statique, pas de malloc dans les callbacks, monitoring heap.

### R3 — Ralentissement Wi-Fi/BLE par le SNN (Probabilité: moyenne, Impact: moyen)
- Le SNN tourne sur le coeur HP (160 MHz) ; si trop gourmand, il vole du CPU aux tâches radio.
- Le Wi-Fi/BLE partagent le même radio 2.4 GHz (time-division).
- **Mitigation** : priorité FreeRTOS SNN < tâches radio, fréquence SNN 10-20 Hz, temps de calcul borné (< 5 ms/step), télémétrie regroupée.

### R4 — Perte de précision neuronale (Probabilité: moyenne, Impact: moyen)
- Quantification INT4/INT8/INT16 adaptative ; la précision peut se dégrader.
- Le SNN ORBE a été validé sur PC (NLMS/RLS38) mais pas sur C6.
- **Mitigation** : comparaison avec le modèle de référence (PC), perte max 1 point, validation sur sessions réservées.

### R5 — Écrasement des partitions P4 (Probabilité: élevée si mal fait, Impact: critique)
- Launcher 3.1.0 `partitionCrawler()` peut effacer la partition factory.
- Les partitions dynamiques peuvent se chevaucher.
- **Mitigation** : bloquer `partitionCrawler()`, sauvegarder la table avant modification, tester sur copie.

### R6 — Bluetooth Classic audio (Probabilité: certaine, Impact: bloquant)
- Le C6 ne supporte pas le Bluetooth Classic (seulement BLE).
- L'audio HFP/A2DP nécessite un contrôleur externe (ESP32 classique ou module dédié).
- **Mitigation** : utiliser le C6 uniquement pour BLE (messagerie, données), audio via un module séparé ou le P4 directement.

### R7 — Coexistence Wi-Fi/BLE (Probabilité: faible, Impact: moyen)
- Le C6 partage une seule radio 2.4 GHz entre Wi-Fi et BLE.
- Multiplexage temporel géré par Espressif, mais un téléchargement Wi-Fi intense peut augmenter la latence BLE.
- **Mitigation** : le SNN peut planifier les communications (priorité, fenêtrage), mais ne remplace pas le mécanisme Espressif.

### R8 — Exploitation du coeur LP (Probabilité: élevée, Impact: faible)
- Le coeur LP (20 MHz, 16 Ko SRAM) peut ne pas avoir accès aux statistiques radio.
- **Mitigation** : expérimental, à valider ; commencer par le coeur HP.

### R9 — Entraînement non reproductible (Probabilité: élevée, Impact: moyen)
- PFor/MimiModel/TinyLM entraînés sur des corpus spécifiques ; pas de reproduction locale.
- **Mitigation** : utiliser les modèles pré-entraînés (SD card), ne pas réentraîner.

### R10 — Compatibilité des versions Hosted (Probabilité: élevée, Impact: critique)
- Meck-P4 0.9.2 (2.0.17) vs Wadamesh (2.12.3) vs Launcher (à vérifier).
- Les signatures API ont changé.
- **Mitigation** : figer une version commune, migrer progressivement, tester chaque étape.

## 10c. Solutions concrètes par risque

### R1/R10 — Incompatibilité Hosted (solution : migration incrémentale)
1. Identifier la version Hosted installée sur le C6 (`esp_hosted_get_version()`).
2. Migrer d'abord le Wi-Fi (SerialC6WiFiInterface.cpp → ESP-WiFi-Remote).
3. Tester le Wi-Fi seul (sans BLE) → valider.
4. Migrer le BLE (SerialC6BLEInterface.cpp → NimBLE).
5. Tester le BLE seul → valider.
6. Tester la coexistence Wi-Fi + BLE → valider.
7. Ne jamais migrer les deux en même temps.

### R2 — Saturation SRAM C6 (solution : budget statique)
- Allocation statique uniquement (pas de malloc dans les callbacks).
- Budget : ESP-IDF + radio + FreeRTOS (~300 Ko) + SNN (~20 Ko) + buffers SDIO (~50 Ko) = ~370 Ko / 512 Ko.
- Monitoring : `heap_caps_get_free_size(MALLOC_CAP_INTERNAL)` toutes les 10 s.
- Alerte si < 50 Ko libre.

### R3/R7 — Ralentissement Wi-Fi/BLE (solution : priorités + fenêtrage)
- Priorité FreeRTOS : radio (15) > SNN (5) > télémétrie (3).
- Fréquence SNN : 10 Hz max, temps de calcul borné à 5 ms/step.
- Télémétrie regroupée : envoyer les stats toutes les 1 s, pas à chaque step.
- Le SNN ne bloque jamais la radio ; il s'interrompt si la radio est active.

### R5 — Écrasement des partitions (solution : Launcher modifié)
- Bloquer `partitionCrawler()` dans le code source.
- Sauvegarder la table des partitions avant toute modification.
- Tester sur une copie (pas sur le device principal).
- Utiliser les mécanismes ESP-IDF standard (`esp_ota_begin/end`, `esp_ota_set_boot_partition`).

### R6 — Bluetooth Classic audio (solution : module externe)
- Le C6 ne supporte pas le BT Classic. Utiliser un module dédié (ESP32 classique) pour l'audio HFP/A2DP.
- Ou utiliser le P4 directement pour l'audio (I2S + ES8311) sans passer par le C6.
- Le BLE (messagerie, données) reste sur le C6.

### R9 — Entraînement non reproductible (solution : modèles pré-entraînés)
- Ne pas réentraîner ; utiliser les poids pré-entraînés (SD card).
- Valider la qualité sur le device (pas sur PC).
- Si qualité insuffisante, utiliser notre Transformer (328 k, entraîné sur TinyStories).

### R10 — Compatibilité des versions (solution : figer une version)
- Choisir ESP-Hosted 2.12.3 (Wadamesh) comme référence.
- Migrer Meck-P4 vers cette version.
- Tester chaque étape séparément.
- Ne jamais mélanger les versions dans le même build.

## 11. Verdict

ACCEPT — architecture ESP-Hosted + ORBE-C6.
- Conserver les pilotes radio Espressif.
- Porter les adaptations Wi-Fi/BLE de Wadamesh vers Meck-P4.
- Choisir une version Hosted commune.
- Ajouter le SNN comme composant autonome.
- Utiliser le canal de donnees personnalises.
- Conserver le LLM sur le P4.
- Rendre le SNN desactivable independamment de la radio.