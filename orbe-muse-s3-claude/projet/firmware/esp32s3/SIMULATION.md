# SPYKORBE et Muse sur ESP32-S3

Essais hors carte le 15 décembre 2026. Profil Waveshare ESP32-S3-Touch-AMOLED-2.06,
ESP-IDF v6.0.3, SDK Muse 5e011153dca517d7f75ac530ab868f083f38880d.
Aucune opération sur la carte. Cette cible reste à confirmer.

## Prédiction et mémoire

Comparer avec bash simulate.sh sous Linux, ESP-IDF actif, gcc et QEMU Xtensa
Espressif dans le PATH. Définir MUSE_HEADERS sur le chemin absolu du répertoire
esp32/components/muse du SDK pour tester aussi l'avatar et la tâche FreeRTOS.
Le dossier sim/reference contient le moteur embarqué précédent. Le fichier
model.h de référence conserve la quantification antérieure. Les graines 7201 à 7205 ont servi
au développement. Les résultats ci-dessous utilisent les graines réservées
18341 à 18345, 2 048 fenêtres par séquence, 64 premières ignorées dans la
moyenne. Chaque mesure compare la prédiction précédente à l'observation
suivante avant apprentissage. Les poids continuent à évoluer pendant le test.

| Entrées synthétiques | MSE initiale | MSE actuelle | Dernière valeur |
|---|---:|---:|---:|
| Sinusoïdes | 0,07098518 | 0,00059153 | 0,00752159 |
| Modes et niveaux simulant Muse | 0,04034628 | 0,02505993 | 0,02897876 |
| Bruit uniforme | 0,08979937 | 0,08522960 | 0,16462531 |
| Motif répété de huit pas | 0,05989477 | 0,00000119 | 0,15885756 |
| Alternance sinus et bruit | 0,08290840 | 0,05765919 | 0,08962846 |

Sur les modes simulés, le temps passé à 200 neurones passe de 1 921 à 4 353
fenêtres sur 10 240. Le meilleur score prédictif peut donc coûter plus de
calcul. Le rappel favorise les motifs courts exactement répétés. Le bruit
reste imprévisible. Les gains combinent plusieurs prédicteurs, sans preuve
d'un avantage du SNN seul. Pas de généralisation établie sur données physiques.

La structure Orb occupe 7 296 octets contre 8 788. La grille de 73 728 octets,
la table de 512 octets, les files et la pile sont distinctes. Les mémoires
de travail et les poids appris dans Muse sont volatils. Au réveil, les poids
restent en RAM, les transitions anciennes sont abandonnées. Les tests ne
couvrent pas la coupure de courant.

## Graphisme et pilotes

Le banc QEMU S3 et les [résultats hôte](audit-results.txt) utilisent le moteur
corrigé. Le test vérifie les huit valeurs prédites du dernier cycle en
consultant la population active à chaque pas. La première version du test
gardait une référence à la population de départ après un changement de taille.
La simulation séparée du panneau Muse complet a été réalisée sur une
révision antérieure.

Le BSP configure le CO5300 via SH8601 en QSPI avec décalage de 22 colonnes.
La carte demande des fenêtres paires. Muse dessine dans des bandes PSRAM de
126 lignes puis alterne deux tampons DMA internes de 6 560 octets. Les bandes
de décodage de l'avatar font 16 lignes. La mise à l'échelle réutilise la
ligne déjà produite dans la bande courante et ne partage pas de tampon
temporaire entre les deux unités LVGL. Accès direct aux cellules conservé
pour les rectangles modifiés. Le rendu conserve les trois lignes du bas
libres et ne change ni les pilotes du constructeur ni les fréquences du bus.

- QEMU ESP32-S3 avec une application de test ESP-IDF et les en-têtes Muse.
  Vérification de la tâche de calcul, de la reprise, du rappel et de
  2 322 125 pixels RGB565 sur 13 tailles de 1 à 519, avec découpes et pas
  de ligne non contigus. Le test vérifie les adresses de la grille et du cortex en PSRAM externe.
- Sous Linux, exécuter python3 test-bands.py /chemin/vers/esp32. Le test
  utilise le code muse_lcd_bands.c et les doublures du SDK. Il compose un
  avatar de 192 pixels dans une surface de 410 × 502 et simule la conversion
  d'ordre des octets de LVGL. 16 images, 1 024 blocs, 6 586 240 octets
  comparés. Le bus physique et le compositeur complet ne sont pas simulés.
- Les modules unittest du SDK test_lcd_band_wait, test_lcd_bands_recovery,
  test_lcd_tearing_effect et test_ui_fb_bands passent 29 tests sur hôte.
- bench-graphics.c mesure 500 mises à l'échelle par taille sur PC. À 192 px,
  11,58 ms au total pour le calcul direct et 8,65 ms avec table sur ce passage. Ces chiffres ne
  donnent ni le débit du S3 ni les images par seconde sur écran.
- Compiler snapshot.c avec les en-têtes Muse, libpng et libm pour capturer
  la première croissance observée pendant la séquence de poses synthétiques.
  L'image PNG montre le rendu de l'avatar seul.

## Simulation de Muse v3

La version Espressif [esp-develop-9.2.2-20261109](https://github.com/espressif/qemu/releases/tag/esp-develop-9.2.2-20261109)
est utilisée sous Linux. Avec le binaire du 17 avril, QEMU s'arrêtait en
erreur pendant le chargement. Activer explicitement la PSRAM octale avec
`-m 8M -global driver=ssi_psram,property=is_octal,value=true` comme dans le
[guide ESP32-S3](https://github.com/espressif/esp-toolchain-docs/blob/main/qemu/esp32s3/README.md).
La mémoire externe passe le test ESP-IDF. La fréquence de 80 MHz est la
configuration annoncée par le firmware, pas une mesure de bande passante.

- `bash simulate.sh` teste le moteur et l'avatar sous FreeRTOS et vérifie
  explicitement 8 388 608 octets de PSRAM et le placement de la grille.
- `bash run-muse-qemu.sh physical` lance les pilotes réels dans QEMU.
  La limite de la flash virtuelle impose de fusionner une copie de 16 Mo.
  La table de partitions finit à cette limite. La PSRAM, le chargement XIP,
  app_main et la sélection de carte passent. Le contrôleur d'alimentation
  ne répond pas et les transactions SPI du panneau échouent.
- `bash run-muse-qemu.sh panel` construit une copie de test jetable.
  Le panneau et les acquittements sont logiciels, le tactile reste relâché,
  le temps LVGL provient du minuteur et Muse utilise le mode sans audio.
  L'application, le moteur neuronal, LVGL et le découpage en bandes de Muse
  tournent ensemble. Aucune validation physique du bus, des interruptions DMA,
  du PMU, du tactile, du son, du réseau ou de l'appairage. La copie de test
  ne doit jamais être installée sur une carte.
- La capture de l'écran virtuel provient exclusivement du tableau virtual_lcd
  de la variante de test, lu à l'arrêt via le moniteur QEMU. Le décodeur
  sim/panel-png.c transforme les 411 640 octets RGB565 en PNG avec libpng.
  orbe-pulse.png est une autre capture du moteur sur hôte avec activité
  simulée et croissance à 200 neurones. Le démarrage Muse reste à 100.
- Le binaire livré dans l'archive conserve le profil physique de 32 Mo,
  les pilotes de carte et l'audio. Le script de paquetage exclut la variante
  avec écran simulé. Il n'y a pas de jeton personnel.

## Différences avec le projet web

La coque initiale et les vingt positions proviennent de la géométrie web.
Les distances des onze plans sont modulées directement sur le S3. Le rendu
emploie une projection perspective et une composition additive RGB565 avec
faces arrière et avant. La carte ne calcule pas la recherche itérative
complète des aires du navigateur. Les traits et halos sont simplifiés.
La surface visible de l'avatar est invalidée à chaque nouvelle révision
pour que les détails fins ne disparaissent pas entre les échantillons 64 × 64.

## Dépôts consultés

- [SPYKORBE](https://github.com/gat45/spykorbe/compare/9a2fdac...11bc462)
  ajoute les archives GENESIS, JARVIX, SOSC et le port Snapdragon. Les
  scripts historiques ne sont pas incorporés dans le firmware.
- [Muse officiel](https://github.com/facebookincubator/muse-gadget-sdk/tree/5e011153dca517d7f75ac530ab868f083f38880d/esp32)
  contient déjà la cible Waveshare, le pilote à bandes et les tests.
- [Seeed](https://github.com/Seeed-Projects/seeedstudio-muse-gadget-sdk)
  apporte surtout des variantes XIAO et reTerminal. [Lichuang](https://github.com/Liu-zhongxian/muse-esp32-s3-lichuang)
  adapte la carte et son interface. [ledienbien-ai](https://github.com/ledienbien-ai/muse-gadget-sdk)
  cible également des cartes supplémentaires. Aucun de ces pilotes n'a été
  substitué au profil Waveshare sans validation de compatibilité.
