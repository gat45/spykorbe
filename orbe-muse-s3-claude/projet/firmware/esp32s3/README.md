# SPYKORBE pour ESP32-S3

## Version autonome USB

Profil de compilation ESP32-S3-DevKitC-1 N8, 8 Mo, sans PSRAM, Arduino 2.0.16.
Exécuter `pio run -e s3` depuis ce dossier. Le fichier firmware.bin est l'application
seule. Vérifier le modèle de carte et préserver le firmware et la NVS existants avant
toute installation. Ce programme autonome ne contient ni écran ni services Muse.

Sur le port USB natif, moniteur série à 115200. Une ligne JSON toutes les 100 ms
donne la population active, le temps de calcul en microsecondes, le compte à rebours
du pulse, les effectifs par précision puis les onze taux de décharge.
La démo démarre sur quatre signaux synthétiques. Envoyer par exemple
`0.3 0.9 0.2 0.5` suivi d'un saut de ligne pour maintenir quatre entrées réelles
normalisées, puis continuer à la cadence voulue. `demo` réactive la démo.
`save` remplace uniquement les 64 poids du prédicteur dans la clé rnn de
spy-orb-v2. Ils sont relus au démarrage. Les poids v1 prédisaient des niveaux,
ils restent séparés de la v2 qui apprend des variations. Aucun enregistrement périodique.

## Avatar pour Muse

Révision de référence du [SDK Muse](https://github.com/facebookincubator/muse-gadget-sdk/tree/5e011153dca517d7f75ac530ab868f083f38880d).
Pour reproduire la compilation sous WSL2, activer ESP-IDF 6.0.3 avec
`source /chemin/esp-idf/export.sh` puis lancer `bash build-muse.sh` ici.
Le script télécharge une copie neuve du SDK, exécute le test hôte et construit
uniquement le profil Waveshare S3 2,06 pouces. Il ne communique pas avec la carte.
Le profil suppose 32 Mo de flash et 8 Mo de PSRAM octale. Aucun jeton personnel
n'est inclus. L'appairage avec le service Muse nécessite sa propre configuration.

Pour une intégration manuelle dans une copie neuve sans avatar personnalisé,
lancer `python3 integrate.py /chemin/vers/esp32`. Ce script copie les sources et
adapte l'invalidation LVGL à la grille fine. Activer ESP-IDF 6.0.3,
suivre la configuration de la carte dans le SDK et, pour la Waveshare AMOLED
2,06 pouces uniquement, lancer depuis esp32 `tools/muse/board.sh build s3-206`.
Choisir le style pixel. Le rendu utilise le niveau audio, la réaction tactile,
le travail en cours et le mode de Muse. Le réseau apprend en RAM dans une
tâche FreeRTOS à basse priorité, à une cadence cible de 10 Hz. Deux files
de profondeur un séparent les entrées des instantanés de rendu. La tâche attend
une pose inédite à chaque pas. Au-delà de 500 ms de pause, elle efface les
traces courtes et conserve la population et les poids appris. La grille et les deux
populations utilisent la PSRAM quand le profil autorise la BSS externe.
Le journal spykorbe indique le pic de durée du calcul sur chaque cycle de
128 fenêtres, la population et le pulse. Ces durées sont à mesurer sur carte.
Les couleurs et coordonnées viennent du projet. Les onze familles pilotent
la coque de src/geometry/equal-shell.js.in. L'export est inclus dans shell.h.
Dans le dépôt complet, `node firmware/esp32s3/export-shell.cjs` le régénère.
Le maillage contient 18 sommets et 27 arêtes. Les onze plans se déplacent
selon les taux de spikes avec un gain réduit pour conserver les mêmes
jonctions. Les 20 points intérieurs reprennent les positions du projet.
La lumière des neurones dépend des décharges et du potentiel de membrane.
Les liens sont sélectionnés parmi les synapses du réseau. L'anneau suit
une croissance validée. Les bandes RGB565 proviennent d'une grille 192 × 192
en PSRAM. L'interface de compatibilité 64 × 64 reste disponible.

## Calcul et vérification

Depuis la racine du dépôt, régénérer model.h avec
`python firmware/esp32s3/export.py` avec NumPy (version testée 2.4.6).
Le modèle exporté contient 200 cellules des quatre types, 1 000 connexions
récurrentes et quatre entrées par cellule. Les deux populations couvrent les
20 groupes. Les poids SNN sont fixes, préquantifiés dans quatre banques
compactées en flash. Le moteur compare une fraction des courants à INT16
à chaque pas et choisit la précision par cellule selon l'écart et le seuil.
Le calcul et les états restent en flottants. Les banques évitent de requantifier
en boucle et occupent ensemble plus de flash qu'une banque INT16 seule.

Pour chacune des quatre entrées, le prédicteur compare le dernier niveau,
la tendance linéaire, une moyenne exponentielle, un modèle récurrent et un
rappel de motif. Il retient la plus faible erreur quadratique récente
avant de produire la prochaine prévision. Le modèle récurrent apprend les
variations par LMS normalisé avec 11 taux, 4 variations avec rétroaction
et un biais. La mémoire circulaire garde 16 observations à quatre octets
et cherche le successeur de la dernière paire connue. Aucune donnée brute
du microphone n'est enregistrée. Le profil Muse S3 conserve le tout en RAM seulement.
C'est une réduction expérimentale du World Model. Chaque fenêtre couvre
5 pas. Toutes les 128 fenêtres, une autre population est évaluée pendant
8 fenêtres de préparation puis 32 de comparaison. Croissance si l'erreur
quadratique cumulée baisse de plus de 2 %, réduction si la petite population
reste à moins de 0,5 % au-dessus de la grande. Ces seuils sont expérimentaux.
Les deux états sont réservés en RAM pour éviter les allocations en boucle.
La réduction économise des calculs hors comparaison.

Depuis ce dossier, définir MUSE sur esp32/components/muse du SDK puis lancer
dans PowerShell avec GCC ou Clang installé

    gcc -std=c11 -O2 -Wall -Wextra -Werror "-I$env:MUSE" check.c -o check.exe -lm
    ./check.exe

Pour comparer les deux versions sous Linux, activer ESP-IDF 6.0.3 et ajouter
QEMU Xtensa Espressif au PATH. Exécuter `bash simulate.sh` dans une copie
Linux du dossier. Les deux versions sont comparées sur PC. QEMU teste
le moteur courant dans une application ESP-IDF avec PSRAM octale. Définir
MUSE_HEADERS sur le chemin absolu de esp32/components/muse. Utiliser le
binaire QEMU Espressif esp-develop-9.2.2-20261109. Voir SIMULATION.md pour
la simulation du firmware Muse et les limites matérielles.

Test PC sur 4 096 fenêtres synthétiques, changements de population, pulse,
quatre précisions, sept modes et bandes RGB565 à 410 pixels.
Le test PC appelle le moteur de manière synchrone. Il ne valide ni les
contraintes temps réel de FreeRTOS, ni les pilotes, ni la consommation sur carte.
