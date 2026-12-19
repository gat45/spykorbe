# Orbe + Muse sur Waveshare ESP32-S3-Touch-AMOLED-1.8 — version Claude (19/12/2026)

Dossier dédié : tout le travail firmware de la session Claude (code, scripts, logs, mesures, rapports,
fichiers à compiler). Rien n'a été modifié ailleurs dans ce dépôt.

## Contenu

| Dossier | Ce qu'il contient |
|---|---|
| `projet/` | Copie du projet `muse-spyke-orbe-claude` : sources firmware (`firmware/esp32s3`, `firmware/m5stick-plus2`, `firmware/orbe-optimise`), `spykorbe/`, `src/`, `tests/`, rapports |
| `projet/firmware/esp32s3/` | **Fichiers à compiler pour la S3** : `s3_18.py` (patcheur du SDK Muse), `integrate.py`, `check.c`, `avatar/` (SNN, scène, coque 11 faces), `jepa_hw/` (gouverneur, world model, chronomètre des tâches) |
| `build/` | Scripts de compilation (`build-s318.sh` …) et `build/logs/` : journaux de compilation et de démarrage |
| `mesures/` | Captures série de la carte (`cap-*.txt`) et banc hôte du world model (`bench_wm.json`) |
| `scripts/` | Scripts de la session : capture série (`seq_n.py`), vérification du polyèdre (`geo11*.py`), banc world model (`bench_wm.py`), patchs successifs (`add_1912*.py`), outils divers |
| `resultats/` | Résultats JEPA matériel (`jepa-m5/result.json`) |

## Compiler (WSL Ubuntu, ESP-IDF v6.0.3)

`build/build-s318.sh` : décompresse le SDK Muse 5e011153 dans `/dev/shm` (arbre jetable), applique
`integrate.py` puis `s3_18.py`, vérifie `check.c`, compile `board.sh build s3-18`. Régler `out=`.
Le SDK Muse lui-même n'est pas inclus (tiers). Flash de l'application seule :
`esptool --chip esp32s3 --port COM6 write-flash 0x20000 muse-gadget.bin` (NVS et appairages intacts).

## Inclus en clair (à la demande du propriétaire du dépôt)

- `build/bins/out-s318-*/` : chaque firmware S3 compilé (muse-gadget.bin, bootloader, table de partitions,
  sdkconfig, flasher_args.json) ; `projet/firmware/m5stick-plus2/images*/` : les images M5StickC Plus2.
- Logs et captures non masqués, preuves REA (`projet/firmware/orbe-optimise/rea/evidence/`), exécutables de test.
- Toujours absents : le SDK Muse (tiers), les jeux de données tiers (`lang-fr/data/`) et les sauvegardes
  flash/NVS (elles contiennent le mot de passe Wi-Fi et le jeton Muse) — en attente de décision.

## Builds S3 (sha256, 16 premiers caractères)

| Build | sha256 | Contenu |
|---|---|---|
| out-s318-pipe2 | 785828dbf256a293 | tâche de rendu séparée, 3 grilles |
| out-s318-faces | 310f45585c939408 | world model des faces + porte de confiance, cadence UI |
| out-s318-faces2 | 71a92a89820b696f | rendu priorité 1 (mesuré pire), score des faces corrigé |
| out-s318-axis | 1d142f1f19a50b7b | axe de rotation choisi par les neurones, spikes sur les faces, lean 10 fps |
| out-s318-tstat | d72a4ecee1bd900a | chronomètre des tâches FreeRTOS |
| out-s318-prio5 | 8054766cdecf0410 | worker des neurones en priorité 5 : plus aucun pic de retard (cap-prio5) |
| out-s318-prio5b | b234eb3fecb72b55 | + parts par image divisées par les images dessinées, chronomètre corrigé (cap-prio5b) |
| out-s318-frag | 05128625e0784415 | + traceur de fragmentation de la RAM interne (cap-frag) |
| out-s318-smooth2 | f66e11d2f554de71 | + déformation des faces lissée sur ~0,15 s, rendu sans rafales de rattrapage |
| out-s318-call | d1f9ef7f2948819a | conversation → lean forcé (l'Orbe fluide tombait à 0,7 fps en appel) |
| out-s318-visible | f782736923038686 | seuls les neurones de la face visible sont dessinés (scène 12 → 9–10 ms) |
| out-s318-pace | adccd443303e10ac | rendu cadencé sur l'écran : dessiné = affiché, orbr 62 % → 20–24 % |
| out-s318-psram | da62f8959c6790a2 | piles Muse en PSRAM + seuil malloc 1024 : bloc 40 Ko mais dessin 55 %+38 % (seuil annulé) |
| out-s318-psram2 | e501a98d019ec805 | **sur la carte** : piles Muse et tâches d'installation en PSRAM (profil S3-206 de Meta), seuil 4096 |
| out-s318-hrow | 656ae1ee17f5aa31 | tampons de ligne du zoom en RAM interne : aucun gain (résultat négatif, annulé) |
| out-s318-zoomq | c8346fd647f7c15b | **sur la carte** : zoom par moyennes au quart de pixel, 2 pixels par mot |
| out-s318-zoomtest | bda609973fe97b42 | TEST de mesure seulement (Orbe noir, zoom supprimé) : ne pas flasher |
| out-s318-lvmeter | 9b5c3ef6f3da97f8 | compteur LVGL : rafraîchissements, pixels invalidés et envoyés |
| out-s318-inval | 463afd5281151911 | **sur la carte, non mesurée** : Orbe redessiné seulement sur nouvelle image ; déformation des faces relative (0–0,20) |

## Résultats mesurés sur la carte (pas sur P4)

- Fragmentation résolue (`mesures/cap-psb1..3.txt`, 3 démarrages) : le traceur (cap-pace) a montré muse_vm
  libérant 18 Ko au boot pendant que tun_tx (pile interne, CONFIG_MUSE_STACKS_IN_PSRAM absent) se créait dans
  le trou → plus grand bloc 11,7 Ko et gouverneur à 25 neurones. Avec CONFIG_MUSE_STACKS_IN_PSRAM et
  CONFIG_HOMEHUB_SETUP_TASKS_IN_PSRAM (comme le profil S3-206 de Meta) : RAM interne libre 70,8 Ko, plus grand
  bloc 34,8 Ko aux 3 démarrages, mode fluide tenu, 11–12 fps affichés = dessinés, rendu 27 ms.
- Seuil SPIRAM_MALLOC_ALWAYSINTERNAL 1024 (cap-psram1..3) : 83 Ko libres, bloc 40 Ko, mais le dessin LVGL
  monte à 55 % + 38 % : annulé, seuil 4096 gardé.
- Tampons de ligne du zoom en RAM interne (cap-hrow1..2) : zoom 480 ms/s inchangé, −3 Ko de bloc : annulé.
- Coût restant en mode fluide (psram2) : dessin LVGL 52–56 % + 34–36 %, orbr 25–34 %, lvgl 21 %, écran 20 %,
  temps libre 11–14 % par cœur ; le zoom bilinéaire 192→352 coûte ~475 ms de CPU par seconde.
- Mode lean en conversation (build call) : pas encore mesuré pendant un appel.
- Zoom au quart de pixel (cap-zoomq1..2) : 32,7 → 27,8 ms par tick UI (−15 %), 480 → 434 ms/s ; dessin LVGL
  54 % + 36 % inchangé à 10,4 fps. Le calcul n'était pas le coût principal.
- Part du zoom (cap-zoomtest, zoom remplacé par des lignes noires) : dessin LVGL 44 % + 25 % à 13 fps, soit
  ~53 ms de CPU par image sans zoom contre ~87 ms avec : le zoom pèse ~40 %, la composition LVGL ~60 %.
  Rendre directement en 352 px ne supprimerait que la part du zoom (et triplerait le coût du rendu).
- Compteur LVGL (cap-lvmeter) : 158 rafraîchissements / 10 s pour 94 nouvelles images ; chacun redessine les
  124 kpx de l'Orbe en 62 ms. 40 % des redessins refaisaient une image identique (muse_ui invalidait à chaque tick).
  Correctif dans le build inval, pas encore mesuré.
- minGRU figé + tête NLMS contre le NLMS des faces actuel (`resultats/mingru-faces/`, SNN de l'Orbe sur PC,
  entrées de bench.c, graines réservées 18341-18343) : moins bon sur 4 types d'entrées sur 5 (muse_proxy +0,386
  contre +0,422 brut). Meilleur seulement sur le motif répété, où des traits aléatoires sans récurrence font
  encore mieux : la récurrence n'apporte rien. Résultat négatif, NLMS gardé. Données synthétiques, pas la carte.
- Fragmentation (4 captures) : lien websocket de Muse connecté → plus grand bloc interne 25,6 Ko, pas de
  lean ; lien coupé → 12–17 Ko (8–11 Ko vus par le gouverneur), lean jusqu'à 25 neurones. Tâche fautive pas
  encore nommée (le traceur n'a vu qu'un démarrage connecté).
- Conversation (cap-frag) : muse_chat 78–80 % du CPU, l'Orbe tombe à 1,5 image/s ; après l'appel, la tâche de
  rendu rattrapait les images perdues (90 % CPU, 33 images/s pendant plus d'une minute) : corrigé dans smooth2.
- prio5b (`mesures/cap-prio5b.txt`, 150 s, sans conversation) : toujours aucun pic de retard (0–7 ms).
  Parts réelles par image dessinée : scène 12 ms, nuage 4,4 ms, liens 5,3–6,3 ms, ancres 1,2–1,5 ms.
  Seule cause des passages en lean : plus grand bloc de RAM interne 10–11 Ko < seuil 12 Ko ; le gouverneur
  descend jusqu'à 50 puis 25 neurones. World model des faces : gated +0,07 → +0,38, brut +0,23 → +0,54.
- Priorité 5 (`mesures/cap-prio5.txt`, 150 s, sans conversation) : aucun pic de retard (lag 0–6 ms) ;
  59 s en mode fluide d'affilée, 25 images dessinées et 12 affichées par seconde. Le gouverneur repasse en
  lean à cause du plus grand bloc de RAM interne (8 Ko < 12 Ko), pas du retard ; à l'écran en veille il
  oscille entre 8 et 16 Ko toutes les 4–5 s. Le zoom lissé coûte ~43 ms par tick UI (dessin LVGL 42 % + 36 %).
  World model des faces (2 faces mobiles) : gated +0,06 → +0,33, brut +0,21 → +0,49 sur 90 s.
- Chronomètre (`mesures/cap-tstat.txt`) : en mode fluide orbr 62 %, dessin LVGL 43 % + 36 %, lvgl 20 %,
  écran 17 %, temps libre 3–5 % par cœur ; le worker des neurones « orbe » est en priorité 1 et attend
  176–214 ms, d'où le passage en lean toutes les ~20 s. En conversation : muse_chat 43–46 %, orbr 44–47 %,
  5–9 fps affichés. Correctif : worker en priorité 5 (build prio5, à mesurer).
- Rendu : 245 images dessinées / 10 s (≈25 fps, 22–30 ms) ; affiché 4,5 à 10 fps selon le mode du gouverneur.
- Le gouverneur passe en « lean » sur des pics de retard du worker des neurones (160–610 ms) ; baisser la
  priorité du rendu ne les supprime pas (résultat négatif, gardé) : cause hors Orbe, à identifier.
- Version axis : 9–10 fps affichés hors conversation (contre 4,5) ; 3 fps pendant une conversation vocale.
- World model des faces : au repos seules 2 faces sur 11 bougent ; sur elles, skill vs persistance
  +0,07 → +0,29 (gated), +0,22 → +0,47 (brut), extrapolation linéaire ≈ −2. Fenêtre courte (70 s).
- Banc hôte JEPA (`scripts/bench_wm.py`) : le 0,449 venait d'une sonde de niveau absolu sous décalage de
  session ; persistance 0,0183 imbattue sur ces données quasi constantes. Les données ne valident pas B2–B9.
- Polyèdre 11 faces (`geo11.py`) : Euler 18−27+11=2, faces planes, convexe jusqu'à un déplacement de 0,20.
