# Rapport — Obtenir le son en Bluetooth sur M5StickC Plus2 (Muse)

**Date :** 16 décembre 2026
**Périmètre :** `firmware/m5stick-plus2/` — analyse statique du code local + docs (`README.md`, `TESTS.md`, `plus2_m6.py`, `bluetooth/*`). Aucun build ni test matériel effectué ici ; les preuves de fonctionnement terrain viennent de `README.md` / `TESTS.md` (relevés existants).

---

## 1. Réponse courte

Le M5StickC Plus2 (ESP32-PICO-V3-02) n'a **pas de sortie audio Bluetooth par lui-même** : il n'a qu'un buzzer interne et un micro PDM. Pour entendre du son en BT, il faut un **casque ou des écouteurs Bluetooth classiques** et l'ESP32 joue le rôle de :

| Mode | Rôle ESP32 | Sens du son | Qualité | Micro |
|------|-----------|-------------|---------|-------|
| **A2DP Source** (`p`) | source audio | M5 → casque (musique / voix Muse) | SBC 44,1 kHz, bonne | micro local M5 (indisponible sur M4.5/M6) |
| **HFP AG** (`h` / autopilote M6) | passerelle mains-libres | aller-retour pendant un **appel** ou une **note** | mono 8 kHz (CVSD) ou 16 kHz (mSBC/WBS) | micro du casque |

**Point clé sur l'image M6 :** M4.5 (base de M6) **désactive complètement l'audio local** (buzzer collé à 0, I2S/PDM supprimés — `plus2_exclusive.py:13-67`). Donc sur M6, **il n'y a plus de son du tout sans casque BT connecté**, et tout le son passe par le Bluetooth.
De plus M4.5/M6 coupent le micro I2S interne (`mic_read` renvoie des zéros, `plus2_exclusive.py:42-49`) : sur M6, l'A2DP sert à **écouter** uniquement ; pour parler, il faut le mode HFP.

**Recommandation pour avoir du son de façon fiable :**
- Pour **écouter** Muse (réponses, notes) : mode **A2DP** (`p`).
- Pour **un appel bidirectionnel** : mode **HFP** (`h`), et si le son hachure/grésille ou est perdu avec le Wi-Fi → repasser le HFP en **CVSD narrowband (`CONFIG_BT_HFP_WBS_ENABLE=n`)** (voir §5), car le mSBC/WBS perd des paquets SCO avec la radio Wi-Fi active.

---

## 2. Ce que fait le firmware (preuves locales)

- **Déclenchement de l'écriture audio vers le casque :** `muse_audio.c` (patché par `plus2_headset.py:58-62`) appelle `headset_write(mono, n, volume)` ; le buzzer reçoit du silence quand `routed` est vrai.
- **Aiguillage HFP prioritaire :** `plus2_mic.py:31-32` insère `if(plus2_hfp_write(src,count,volume)) return true;` en tête de `headset_write`. `plus2_hfp_write` ne renvoie vrai que si `requested` est actif (`plus2_hfp.c:212-218`).
- **Route persistante :** `plus2_route.py:15-24` définit `ROUTE_LOCAL=0`, `ROUTE_HFP=1`, `ROUTE_MUSIC=2` ; `headset_write` renvoie `plus2_route_get()!=ROUTE_LOCAL` quand aucun flux A2DP n'est ouvert : en route HFP/MUSIC le buzzer est donc muet même hors appel.
- **HFP (M4-HFP → M6) :** `CONFIG_BT_HFP_AG_ENABLE=y`, `CONFIG_BT_HFP_AUDIO_DATA_PATH_HCI=y`, `CONFIG_BTDM_CTRL_BR_EDR_MAX_SYNC_CONN=1` (`plus2_mic.py:17-24`), confirmé dans `images-claude/Muse-Plus2-M5-toutenun-M6.sdkconfig` (`CONFIG_BT_HFP_WBS_ENABLE=y`, `CONFIG_BTDM_CTRL_BR_EDR_SCO_DATA_PATH_HCI=y`).
- **A2DP :** `headset.c` — `esp_a2d_source_init()` + callback PCM ; `p` lance `CHECK_SRC_RDY` → `START` → `AUDIO` → `begin_stream()` qui lit le format SBC (`SBC PCM %u Hz x %u`), remplit une file mono de 100 ms (`README.md:67`).
- **M6 (autopilote) :** `plus2_m6.py:49-53` déclenche `headset_command('a')` quand `muse_wifi_connected()` et `t > 20 s` ; `plus2_m6.py:60-79` : `a` = autopilote → `b` (appareils mémorisés) → `0` (premier appareil) → à la connexion, `ROUTE_HFP` + `plus2_hfp_select(target)`.
- **M6 (corrections audio) :** 
  - mute local qui étouffait le casque corrigé (`plus2_m6.py:167-173`) ;
  - note push-to-talk ouvre le SCO et le referme 120 s après retour au repos (`plus2_m6.py:134-165`) ;
  - volume divisé par 4 supprimé (`plus2_m6.py:208-214`) ;
  - micro casque atténué de −12 dB (`plus2_m6.py:197-206`) ;
  - anneau de réponse 150 ms + pré-remplissage 50 ms contre les clics (`plus2_m6.py:216-228`) ;
  - cadencement des réponses de note (`plus2_m6.py:184-195`) ;
  - bouton du casque : `AT+BVRA=0` **ou** `1` démarre un appel (`plus2_m6.py:94-106`).
- **Veille/route forcée :** `plus2_route.py:33` — `x` remet `ROUTE_LOCAL` ; `plus2_route.py:36-38` — à la reconnexion, `h`/`p` sont rejoués selon la route mémorisée.

---

## 3. Procédure A2DP — écouter Muse dans un casque/écouteurs BT

Prérequis : image avec A2DP (M3-BT, M4.4, ou M6) ; casque **appairé** au préalable.

1. Brancher le M5 en USB et ouvrir la console :
   ```powershell
   py -3.12 casque.py
   ```
   (ou en une commande : `py -3.12 casque.py s`.)
2. Mettre le casque en mode appairage, taper `s`, attendre `scan done`, choisir le numéro affiché (`0`…`9`) :
   ```
   > s
   0 Shokz ... [xx yy]
   scan done, devices=...
   > 0
   ```
3. Attendre `link=2` (A2DP connecté) ; vérifier avec `m` (`headset: stage=3 link=1 audio=0 ...`).
4. Taper `p` :
   ```
   > p
   ```
   Logs attendus : `SBC PCM 44100 Hz x 2` (ou 48000), puis `audio=1`, et dans `m` : `stage=4 link=1 audio=1 pcm=… dropped=0`.
5. Déclencher une voix Muse (appui court A pour un appel, appui long pour une note, ou lecture d'un extrait) : le son part vers le casque, le buzzer reste muet.
6. En cas de perte de liaison : `x`, puis resélectionner le casque (`0..9`) et refaire `p`. `m` affiche les compteurs (`pcm`, `dropped`, `free`, `block`, `psram`).

> **Sur M6 :** l'autopilote se connecte tout seul au premier casque mémorisé et force `ROUTE_HFP` (donc silencieux hors appel). Pour écouter en A2DP sur M6, envoyer `p` (`py -3.12 casque.py p`) : `plus2_route` bascule en `ROUTE_MUSIC`, le SLC HFP est fermé, l'A2DP reste actif. Le micro interne étant désactivé sur M4.5/M6, l'A2DP ne permet pas de parler dans Muse (utiliser HFP pour un appel).

Preuve terrain existante (`TESTS.md:65`, `README.md:71`) : sur M4.4, le test MP3 local a alimenté la file A2DP avec 58 752 échantillons, **aucun rejet**, SBC 44,1 kHz stéréo, et l'utilisateur a confirmé une **voix claire dans les Shokz**. Le retour utilisateur mentionne aussi une réponse de Muse dans le casque.

---

## 4. Procédure HFP — appel bidirectionnel (micro + oreillette du casque)

Prérequis : image avec HFP AG (M4-HFP, M4.1→M4.4, ou M6) ; casque compatible mains-libres (HFP).

1. `py -3.12 casque.py s`, puis numéro du casque, attendre `link=2`.
2. Taper `h` **avant** tout `p` :
   ```
   > h
   ```
   (Sur M6, l'autopilote fait `h` automatiquement après la connexion.)
3. Attendre les logs :
   - `orbe_hfp: connection=3` (SLC connecté) ;
   - `orbe_hfp: armed=1 slc=1 ...` via `m`.
4. Démarrer un canal vocal :
   - **Appel Muse :** appui court sur A → logs `orbe_hfp: call input=headset`, `SCO request ESP_OK`, puis `orbe_hfp: audio=4 Hz=16000` (mSBC) ou `Hz=8000` (CVSD). Parler dans le casque, raccrocher avec A.
   - **Note push-to-talk (M6) :** appui long sur A ; `can_record()` ouvre le SCO (`plus2_m6.py:142-148`) et la réponse est jouée dans le casque ; le lien se referme 120 s après le retour au repos.
   - **Bouton du casque (M6) :** un appui (BVRA=0 ou 1) démarre l'appel.
5. Vérifier les compteurs avec `m` :
   ```
   orbe_hfp: armed=1 slc=1 call=1 Hz=16000 packets=N mic=... active=... tx=... lost=…/… short=…/…
   headset: stage=4 link=1 audio=1 pcm=… dropped=0 free=… block=… psram=…
   ```
   et sur M6, le diagnostic :
   ```
   orbe_hfp: diag speaker calls=… pushed=… not_in_call=… no_sco=… muted=… in_peak=…
   ```
6. Raccrocher avec A. `p` hors appel passe en A2DP ; `x` déconnecte le casque.

**Interprétation rapide des compteurs :**
- `not_in_call` élevé : l'audio arrive mais `requested` est faux → pas d'appel/note actif (normal hors appel).
- `no_sco` élevé : `requested` vrai mais `rate==0` (SCO pas établi) → voir `SCO request`/`audio=` dans les logs.
- `muted` élevé : volume Muse à 0 ou drapeau mute (corrigé en M6 item 8).
- `pushed`/`tx` qui montent mais `lost` énorme : saturation/drops SCO → passer en CVSD (§5).
- `short` qui monte / clics : sous-alimentation de l'anneau → M6 item 13 (anneau 150 ms + prime).

---

## 5. Correctif pour le son HFP avec Wi-Fi : repasser en CVSD (narrowband)

**Constat :** le commentaire de `plus2_m6.py:175-178` documente que le **wideband mSBC over HCI perd des données avec le Wi-Fi** sur ESP32 :
`tx lost=1 245 448 sur 1 350 392 poussés, mic lost=298 720` (source citée : esp32.com « HFP AG over HCI, outgoing SCO link drops data »).
Or `plus2_m6.py:180-182` **ré-active** `CONFIG_BT_HFP_WBS_ENABLE=y` (wideband) tout en imprimant « narrowband CVSD ». L'image M6 contient donc du mSBC, ce qui peut expliquer un son HFP inaudible, haché ou des compteurs `lost`/`short` élevés.

**Action :**
1. Dans `plus2_m6.py`, remplacer le bloc 9 (lignes 179-182) pour **supprimer** WBS au lieu de le ré-ajouter :
   ```python
   board = root / 'devices/sdkconfig.muse-m5stack-stickc-plus2'
   s = re.sub(r'^CONFIG_BT_HFP_WBS_ENABLE=.*\n', '', board.read_text(), flags=re.M)
   board.write_text(s + "\n# plus2 M6: narrowband CVSD (mSBC over HCI drops with Wi-Fi)\nCONFIG_BT_HFP_WBS_ENABLE=n\n")
   print('plus2_m6: HFP narrowband CVSD')
   ```
2. Reconstruire l'image M6 (`M6=1 bash build-allinone.sh` sous ESP-IDF 6.0.3, comme d'habitude — le script exige l'environnement Linux/WSL décrit dans `build-allinone.sh:5-8`).
3. Vérifier dans le `.sdkconfig` généré : `CONFIG_BT_HFP_WBS_ENABLE` non activé ; au runtime, le log `orbe_hfp: audio=4 Hz=8000` confirme le CVSD.
4. `plus2_hfp.c` gère déjà le 8 kHz (`incoming` repeat 2, `outgoing` décimation 2, `hf_push`/`hf_pop`), et l'anneau `HF_SAMPLES=2400` reste valable (150 ms réels dans les deux modes, car les échantillons sont stockés à 16 kHz).

> Variante : si le casque ne propose que du mSBC ou si l'on tient au wideband, il faut tester avec le Wi-Fi coupé pour confirmer que les drops viennent bien de la coexistence radio, et surveiller `lost`/`short` dans `casque.py m`.

---

## 6. Tableau de diagnostic — « pas de son en BT »

| Symptôme | Cause probable | Preuve / où regarder | Action |
|----------|----------------|----------------------|--------|
| Aucun son, même buzzer | Audio local désactivé sur M4.5/M6 ; aucun casque connecté | `plus2_exclusive.py:13-67` ; `route` | Connecter un casque BT (voir §3/§4) |
| Casque connecté, silence total | `route=0` ou route HFP/MUSIC sans appel | `casque.py m` (« route=… ») ; `headset_write` renvoie muet | Envoyer `h` ou `p`, ou `x` puis resélectionner |
| M6 : jamais connecté seul | Autopilote exige Wi-Fi connecté + >20 s + casque **mémorisé** | `plus2_m6.py:49-53`, `60-79` | Attendre, ou `casque.py a` ; sinon `s` + numéro + `h` |
| A2DP : `pcm=0`, `dropped` monte | Flux SBC non démarré / moteur média en échec | logs `SBC PCM`, `media cmd=… status=…` | Vérifier `link=2`, refaire `p` ; sinon `x` puis resélection |
| HFP : `slc=1` mais `no_sco` | SCO non établi ou `requested` faux | `orbe_hfp: audio=`, `SCO request`, `call input=` | Démarrer un appel (A court) ou une note (A long, M6) ; vérifier `audio=4` |
| HFP : son haché / perdu | mSBC (WBS) + Wi-Fi | `lost`, `short` dans `casque.py m` ; `plus2_m6.py:175-178` | Passer en CVSD (§5) |
| HFP : son très faible | volume/4, mute local, gain micro | `plus2_m6.py:167-173`, `208-214`, `197-206` | Utiliser M6 (corrections) ; monter le volume du casque et de Muse |
| Clics / bruit de vinyle | anneau trop petit, sous-alimentation | `short` élevé ; `plus2_m6.py:216-228` | Utiliser M6 (anneau 150 ms + prime) ; sinon M4.4→M6 |
| Micro casque saturé | gain 30 dB Muse + AGC casque | `plus2_m6.py:197-206` | M6 applique −12 dB ; sinon réduire le gain micro |
| Son OK mais `dropped>0` | file A2DP débordée | `headset: … dropped=…` | Réduire la charge CPU (M6 SNN interrupt), vérifier RAM/PSRAM |
| Coupure totale après perte de liaison | Le buzzer reste muet en route HFP/MUSIC ; 3 reconnexions max | `README.md:15`, `plus2_route.py`, `headset.c:schedule` | Terminer l'appel ; `x` (ou `casque.py 0`) puis `h`/`p` ; redémarrer si radio_failed |

---

## 7. Références

- **Local :** `README.md` (M3-BT, M4-HFP, M4.4), `TESTS.md:61-69` (Shokz A2DP/HFP), `bluetooth/plus2_hfp.c`, `bluetooth/headset.c`, `bluetooth/hf_pcm.h`, `plus2_m6.py`, `plus2_route.py`, `plus2_mic.py`, `plus2_exclusive.py`, `prepare.sh`, `build-allinone.sh`, `images-claude/Muse-Plus2-M5-toutenun-M6.sdkconfig`.
- **Externe :**
  - ESP-IDF 6.0.3 — HFP AG API : https://docs.espressif.com/projects/esp-idf/en/v6.0.3/esp32/api-reference/bluetooth/esp_hf_ag.html (HCI audio data path, WBS).
  - ESP-IDF — exemple A2DP Source : https://github.com/espressif/esp-idf/tree/v6.0.3/examples/bluetooth/bluedroid/classic_bt/a2dp_source
  - Correctif Espressif trames A2DP : https://github.com/espressif/esp-idf/commit/3ed036d2ba4dec5c463e9419e8557d6c196a34f4
  - Rapport d'audit BT précédent : `../RAPPORT-BT-CLAUDE.md` (B1–B6 corrigés : reprise HFP, coupure SCO, etc.).
  - Rapport bugs croisés : `RAPPORT-BUGS-CROISES.md` (F1 : contradiction WBS/CVSD ; F2 : profils sans BLE).

---

## 8. Limites / restant à valider sur carte

- Aucun build ni flash effectué dans cette passe : le correctif CVSD (§5) est à compiler et tester.
- La qualité acoustique réelle HFP (CVSD vs mSBC) et le taux de perte avec Wi-Fi actif restent à mesurer sur la carte avec `casque.py m`.
- Le comportement exact après une perte de liaison pendant un appel (reprise SCO) reste « à vérifier » selon `README.md:15`.
- L'image M6 n'a pas de journal de test matériel complet dans le dépôt : vérifier les logs `orbe_hfp:` et `headset:` après chaque essai.
