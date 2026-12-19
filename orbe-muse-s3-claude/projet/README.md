# Muse · Spyke Orbe

L’Orbe embarquée visualise un réseau de neurones impulsionnels sur onze faces.
La lumière suit les décharges. L’anneau apparaît quand le comparateur adopte
la population de 200 cellules après un essai à 100.

![Rendu RGB565 sur PC à la première croissance mesurée, 200 cellules](firmware/esp32s3/orbe-pulse.png)

Cette capture vient du [rendu hôte](firmware/esp32s3/snapshot.c) sur une séquence synthétique.

## Choisir une cible

| Carte | Version | Compilation depuis la racine |
|---|---|---|
| [M5StickC Plus2](firmware/m5stick-plus2/README.md) · ESP32 classique | Démo ST7789, simulation et Muse | `bash firmware/m5stick-plus2/build.sh` |
| [Waveshare ESP32-S3-Touch-AMOLED-2.06](firmware/esp32s3/README.md) | Muse, flash 32 Mo et PSRAM octale 8 Mo | `bash firmware/esp32s3/build-muse.sh` |
| [ESP32-S3-DevKitC-1 N8](firmware/esp32s3/src/main.cpp) | Moteur USB autonome sans Muse | `pio run -d firmware/esp32s3 -e s3` |

Les scripts Muse utilisent Linux ou WSL2 avec ESP-IDF **6.0.3** activé,
GCC, Python 3, curl, tar et le [SDK Muse épinglé](https://github.com/facebookincubator/muse-gadget-sdk/tree/5e011153dca517d7f75ac530ab868f083f38880d).
Ils créent un dossier de compilation séparé et ne flashent aucune carte.
Le profil USB nécessite PlatformIO. Les profils ne partagent pas tous le
même partitionnement. Garder les sauvegardes et jetons hors du dépôt.

## Ce que le réseau apprend

Le [moteur C](firmware/esp32s3/avatar/cortex.h) sélectionne des poids fixes
INT2, INT4, INT8 et INT16 par cellule. Les états restent flottants.
Onze taux de décharge, les variations des quatre entrées et un biais alimentent
un prédicteur récurrent. Il apprend à anticiper la pose suivante de Muse.
Il ne traite pas la parole et ne commande pas les réponses du service.
Les 16 poses récentes restent en RAM. Sur le M5 avec Muse, une sauvegarde
distincte conserve les coefficients et la population entre démarrages.

Au repos, la vitesse de rotation dépend aussi de la valeur absolue du
potentiel des cellules, rapportée à leur seuil. Si le réseau est totalement
silencieux et déchargé, le mouvement cesse. Le grand anneau reste lié à la
croissance. Sur le banc hôte, 100 images espacées de 120 ms à l’état
IDLE ont produit 6,12 radians de rotation après stabilisation.

Le [prédicteur matériel du Plus2](firmware/esp32s3/avatar/forecast.h)
dispose de trois sorties et de 57 coefficients flottants en RAM. Il utilise
les onze taux, les quatre entrées de pose, trois variations de ressources
et un biais. La cible est la prochaine observation du moteur, à cadence
variable. Les mesures sont le temps de calcul de la tâche neuronale
(instantané compris, plafonné à 100 ms), la RAM interne libre et la PSRAM libre.
Les prévisions sont évaluées avant apprentissage. Une pause supérieure
à 500 ms interrompt la comparaison entre les deux observations.

Le moniteur USB affiche les prévisions toutes les 128 comparaisons.
Les canaux 0, 1 et 2 correspondent respectivement à la durée, la RAM et la
PSRAM. Comparer `mse_e12` à `hold_e12` pour chaque canal séparément.
Les deux erreurs quadratiques moyennes normalisées sont multipliées
par 10¹². Une valeur plus basse pour le modèle indique un avantage
sur la répétition de la dernière mesure pendant cette fenêtre.
Ce module est expérimental et ses coefficients ne sont pas sauvegardés.

La quantification INT2 ajuste séparément l’échelle des connexions récurrentes
en minimisant leur erreur quadratique. En INT2 uniforme, 205 liens sur 260
à 100 cellules et 789 sur 1 000 à 200 cellules ont un poids non nul.
Les mesures de rotation et de quantification sont des essais sur hôte.
Le test matériel du 15 décembre concerne la version précédente, eff1842.

## Contrôles sans carte

```bash
bash tests/host.sh
# Avec une copie du SDK Muse au commit indiqué
bash tests/host.sh /chemin/vers/muse-gadget-sdk/esp32
```

Le premier test vérifie la mémoire et compare quatre variantes sur cinq
signaux avec les [mesures de référence](firmware/esp32s3/audit-results.txt).
Le second ajoute le rendu et les variantes de diagnostic M5.
Voir les [essais S3](firmware/esp32s3/SIMULATION.md) et le [diagnostic iPhone](firmware/m5stick-plus2/DIAGNOSTIC-IOS.md).
L’appairage iPhone n’est pas validé. La radio ne se teste pas dans QEMU.

Les exports sont fournis. Pour les régénérer depuis cette copie du
[projet SPYKORBE](https://github.com/gat45/spykorbe), utiliser Node.js et
Python 3.12 avec NumPy 2.4.6.

```bash
python3 firmware/esp32s3/export.py
node firmware/esp32s3/export-shell.cjs
```
