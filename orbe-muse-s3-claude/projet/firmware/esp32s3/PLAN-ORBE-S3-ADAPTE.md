# Plan ORBE-S3, adapté à la carte réelle (18/12/2026)

Carte : Waveshare ESP32-S3-Touch-AMOLED-**1.8**, 16 Mo de flash, 8 Mo de PSRAM, Muse SDK 5e011153 + SpykOrbe.
Ce document reprend le plan « ORBE-S3 Fusion Agent » collé dans la conversation et le confronte aux mesures de la carte.

## 1. Le budget réel (mesuré sur la carte, pas sur hôte)

| Ressource | Muse + Orbe (aujourd'hui) | Source |
|---|---|---|
| SRAM interne libre | 28–34 Ko, minimum 17–20 Ko, plus grand bloc 18–24 Ko | heartbeat + lignes hwj, boot-gouverneur*.log |
| PSRAM libre | ~2,4 Mo (Muse + avatar en prennent ~5,6 Mo) | hwj |
| Flash libre | **0** : ota_0 4 Mo, ota_1 4 Mo, apps 2 Mo, files 4 Mo, mg_queue 1,8 Mo | partition-table.bin |
| microSD | 7,5 Go, 1 ligne à 20 MHz : écriture 1,0 Mo/s, lecture 1,6 Mo/s | SD-CARTE.md |

Conséquence : **avec Muse en marche, il n'y a pas de place pour un LLM local**.
- Le 28,9 M de slvDev/esp32-ai a besoin de 12,5 Mo de flash libre pour sa table PLE, qu'on ne peut pas mapper depuis la SD.
- Le 3,3 M INT8 de doryiii a besoin de 3,3 Mo de PSRAM, alors qu'il en reste 2,4 Mo.
- Ziggy annonce 90–140 Ko de SRAM libre, sans Muse. On en a 17–34.

Changer la table de partitions (pour libérer ota_1, par exemple) effacerait la sauvegarde de retour arrière et risquerait la NVS (jeton, appairage). C'est exclu sans ton accord explicite.

## 2. Vérification des sources citées (GitHub, 18/12)

| Projet | Ce qui est vrai | Ce qui change pour toi |
|---|---|---|
| slvDev/esp32-ai | 28,9 M paramètres, dont 25 M en table flash, 9,88 tok/s, S3 8 Mo/16 Mo | Il faut toute la flash, donc sans Muse. Entraîné sur des histoires, pas d'outils |
| doryiii/esp32-llm | 260 K FP32 à ~30 tok/s, 3,3 M INT8 à ~12 tok/s | Le 3,3 M ne tient pas dans les 2,4 Mo de PSRAM libres |
| cyfrit/p-for-llm | 180,9 M, Instruct + Agent « extrêmement précoces », P4 32 Mo PSRAM, poids passés par USB | Pas une carte autonome, ni un S3. Ça montre surtout que le seuil de 500 M n'est pas une loi |
| mjbeswick/ziggy | Compagnon hors ligne, arène SRAM de 84 Ko, moteur de **règles** | Écrit pour la **1.75**, pas la 1.8 (même famille, broches à vérifier) ; en anglais ; sans Muse |
| lokutor-ai/oido | **v2 du 3/11/2026 : temps réel sur un cœur** (RTF 0,54–0,72) | Le plan citait la v1, « pas temps réel ». Seulement anglais/espagnol, GPL-3.0 |

Ma correction : j'avais dit « il faut ~0,5 milliard de paramètres pour un agent ». C'est faux. Pour un **jeu d'outils fermé**, un petit modèle d'intentions suffit (voir MASSIVE). Il n'a pas besoin de savoir converser.

## 3. Deux modes, pas un

**Mode A : Muse + Orbe, la carte d'aujourd'hui.**
- **Sur la carte.**
  - Le SNN et le modèle du monde à 8 canaux prévoient le coût CPU, la RAM, le plus grand bloc, la PSRAM, le RSSI, les paquets et la latence. Ils signalent aussi une « surprise ».
  - Le gouverneur fait varier N (100 ou 200 neurones, 10 ou 5 Hz) selon le besoin et le budget.
  - Les outils sont exposés sur la console : `>orb.status`, `>orb.gov=`, `>orb.thresh=`.
- **Sur le PC.** `agent/orbe_agent.py` : un agent qui appelle ces outils avec ton llama-server et un modèle local.
- **Muse** reste la voix et la conversation.

**Mode B : ORBE hors ligne, un autre firmware.**
- On flashe un firmware sans Muse dans ota_1, et on revient au mode A par l'otadata.
- Il faudra ton accord : ça écrase la copie de secours dans ota_1, qu'on garde aussi sur le PC.
- Budget probable : environ 3,5 Mo d'application, plus de 7 Mo de PSRAM, et la SRAM que Muse n'utilise plus.
- Ce mode reprend les principes de Ziggy et du plan :
  - une arène audio partagée ;
  - des intentions directes depuis la voix (Speech-MASSIVE FR) ;
  - un minGRU de 331 K pour la parole libre ;
  - les outils locaux : minuteur, notes sur la SD, gouverneur.

## 4. Ordre de travail adapté

| Phase | Où | Test | Critère |
|---|---|---|---|
| P0 ✅ en cours | Carte, mode A | Lignes hwj sur la SD (10 Hz), gouverneur, pause de l'Orbe sous l'avatar | Pas de chute de SRAM, aucun panic, `min` au moins égal à celui d'avant |
| P0b | PC | JEPA et modèle du monde entraînés sur les **vrais** logs SD de la S3 | Doivent battre la persistance et ridge, sinon résultat négatif gardé |
| P1 | PC puis carte | Export C du minGRU de 331 K, parité Python/C (comme check_jepa.py) | Erreur max < 1e-4 |
| P2 | PC | Comparer INT3, INT4 et INT8 sur le minGRU | Perplexité et rang 1 sur les 3 graines |
| P3 | PC | Classeur d'intentions FR (MASSIVE), entre 422 K et 1 M | Exactitude des intentions et des arguments |
| P5 | Carte | SNN contre ridge et règles sur la gouvernance | Gain causal mesuré, sinon on garde ridge |
| P10 | Carte, mode B | Agent sans réseau : 20 missions écrites d'avance | Taux de réussite et SRAM maximale |

Je ne garde pas, pour l'instant :
- les experts chargés depuis la SD (1,6 Mo/s, et à prouver contre LRU) ;
- le JEPA avec professeur ;
- les fonctions de la V3 tant que les défauts du contre-test ne sont pas corrigés ;
- MTP et D2/SOSC.

## 4b. La microSD (7,5 Go) : la mémoire longue de l'Orbe

Mesures sur la carte (1 ligne, 20 MHz) :
- écriture 1,0 Mo/s ;
- lecture 1,6 Mo/s.

C'est 5 à 18 fois plus lent que la flash, mais ça fait 7,5 Go sans toucher aux partitions de Muse. Le RAID 0 n'a pas de sens : la carte n'est câblée que sur une ligne.

| Usage | Mode | État |
|---|---|---|
| Relevés matériels `hwj/<boot>.log` à 10 Hz, pour entraîner le JEPA et le modèle du monde sur PC | A | ✅ en service |
| État appris (lecture SNN + modèle du monde) dans `orbe/state.bin` + `state.bak`, toutes les 2 min | A | ✅ nouveau (détails sous le tableau) |
| Journal des décisions de l'agent | A | Écrit par le PC aujourd'hui, par la carte ensuite |
| Notes et mémoire personnelle (outils note et rappel) | A puis B | À faire |
| Poids du mode B (minGRU, intentions, audio) : lus une fois vers la PSRAM | B | À faire ; environ 0,7 s pour 1 Mo |
| Engram / n-grammes : accès par clé | B | À mesurer : latence d'un accès aléatoire de 4 Ko |
| Experts chargés à la demande | B | Seulement s'ils battent LRU et le routage fixe |

Avec une carte SD présente, l'état appris ne s'écrit plus en NVS :
- pas de gel de la flash pendant l'écriture ;
- pas d'usure de la partition qui garde le jeton et l'appairage.

Sans carte, la NVS reste la solution de secours.

La SD ne remplace pas la flash pour le PLE de slvDev : sa table est lue par mmap à chaque token, et une SD ne se mappe pas.

## 4c. Paliers de neurones (gouverneur)

| Palier | Neurones | Cadence | Quand |
|---|---|---|---|
| 0 normal | 100, ou 200 si la grande population prédit 2 % mieux | 10 Hz | De la marge |
| 1 économe | 100 | 5 Hz | Bloc, RAM prévue ou latence au-delà des seuils |
| 2 | 50 | 5 Hz | Toujours serré après 2 s |
| 3 | 25 | 5 Hz | Toujours serré 2 s plus tard |

Le gouverneur remonte d'un palier après 5 s de marge.

Chaque face garde sa part de cellules, au moins une : les onze faces et leurs taux restent valides même à 25 neurones.

L'agent fixe le palier avec `orb_set_cells`, ou le laisse en `auto`.

La qualité de prévision à 25 et 50 neurones reste **à mesurer**. La « skill » de chaque canal est donnée par `orb.status`.

## 5. Croissance neuronale (ce qui existe, ce qui reste)

**Existe.**
- Une population concurrente de 200 neurones remplace celle de 100 si elle prédit au moins 2 % mieux, et seulement si le budget le permet.
- En mode économe, la grande population est recopiée dans la petite, donc l'apprentissage est conservé.

**Reste à faire, mesuré à chaque fois.**
- Groupes spécialisés ajoutés un par un.
- Neurones redondants retirés selon leur contribution (au sens FID).
- Point de retour arrière.
- Précision par octet.
- Constantes de temps corrigées quand on passe de 10 à 5 Hz : aujourd'hui, la dynamique est par pas, pas par seconde.
