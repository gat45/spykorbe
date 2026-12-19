# Plus2 M · Banc Bluetooth A2DP

**Banc séparé, compilé hors carte. Le firmware Muse avec sortie casque est [M3-BT](../README.md).** Ce banc envoie uniquement un extrait vocal public du SDK aux écouteurs. Il ne contient ni interface Muse ni accès au compte. Il initialise le pilote Wi-Fi en station sans identifiants, avec huit tampons TX. Il active le contrôleur double mode et Bluedroid avec GATTS. Les services NimBLE de Muse ne sont pas portés. Installer ce banc interromprait donc la connexion Muse. Aucun port série n’est ouvert par le script de construction.

## Construction

Avec ESP-IDF 6.0.3 activé et la copie [du SDK Muse épinglé](https://github.com/facebookincubator/muse-gadget-sdk/tree/5e011153dca517d7f75ac530ab868f083f38880d/esp32), exécuter `bash firmware/m5stick-plus2/bluetooth/build.sh /chemin/vers/esp32`. Les empreintes de la table 8 Mo, de l’extrait public et de la source SBC sont vérifiées. L’image de laboratoire est produite dans un répertoire temporaire, hors du dossier des applications signées.

- [ESP-IDF A2DP Source](https://github.com/espressif/esp-idf/tree/v6.0.3/examples/bluetooth/bluedroid/classic_bt/a2dp_source) fournit la séquence de démarrage. La source accepte un seul casque SBC. Pas de micro HFP.
- Le [correctif Espressif](https://github.com/espressif/esp-idf/commit/3ed036d2ba4dec5c463e9419e8557d6c196a34f4) élargit le nombre de trames en attente avant limitation. CMake génère une copie corrigée exclusivement pour ce banc et vérifie l’objet lié. La fonction renvoie toujours le nombre limité de trames. Le contrôle [des mutex et sémaphores](https://github.com/espressif/esp-idf/commit/863004060215b4730aafa15914729175a2f0f173) est déjà présent localement.
- Le format en cours est lu à partir de la même configuration SBC que l’encodeur. Cette fonction privée dépend de la version exacte du SDK. La lecture PCM ne prend aucun verrou applicatif et ne fait aucune allocation. Le son est atténué numériquement de 12 dB, le volume distant reste inchangé.
- Le tampon mono de 100 ms occupe 3 200 octets en PSRAM. Les 40 octets de contrôle restent en mémoire interne. La table de liaison confirme aussi 7 296 octets pour le cortex et 2 176 pour le World Model en PSRAM. Le fichier PCM de test est en flash. Ces tailles ne couvrent pas les allocations dynamiques de la pile radio.
- La [webradio](https://github.com/rbaling-hub/esp32-bt-webradio/blob/56f246d9431a5fcdcb5b0ff49d9330c54c4bd38b/sdkconfig.defaults) fonctionne en Bluetooth classique seul. Ses résultats mémoire ne sont pas transposables à Muse en double mode.

## Protocole réservé au banc

Console UART 115200. Démarrer avec le volume des écouteurs bas. `s` lance la recherche, puis `0` à `9` choisit explicitement un appareil après la fin de la recherche. Les noms et les deux derniers octets de l’adresse apparaissent dans la console locale. N’utiliser que des appareils identifiés. Le banc accepte SSP Just Works et refuse les anciens codes PIN et la comparaison numérique. `p` demande une lecture, `m` affiche les mesures, `x` arrête les tentatives et déconnecte. Aucune lecture automatique.

Après perte radio anormale, trois essais après 2, 4 et 8 secondes se limitent au casque sélectionné pour cette session. Un arrêt volontaire annule les essais. Le banc ne réinitialise pas la NVS. Bluedroid peut y conserver ses propres liaisons. Le cortex et les prédictions du banc sont volatils et ne remplacent jamais les clés de L. Les entrées du cortex sont la liaison, la lecture, la RAM et la PSRAM. Les phases de transfert et de parole suspendent les comparaisons de populations.

## Vérifications hors carte

Le test compile le calcul réel des trames avant et après correction. Avant correction, 256 trames dues donnent zéro. Après correction, les 28 700 combinaisons de 0 à 1 024 trames dues et de 0 à 27 emplacements occupés respectent le plafond. Ce test isole le compteur sans simuler les perturbations radio.

Les 58 752 échantillons de la réponse SDK donnent 161 936 trames à 44,1 kHz et 176 256 à 48 kHz, en mono et en stéréo. Les tests comparent chaque échantillon à une référence, y compris les reprises après interruption, les écritures partielles et les passages de fin de tampon. La réception acoustique, le débit réel avec Wi-Fi actif, la gestion de l’appairage et la marge mémoire en conversation demandent une validation matérielle.
