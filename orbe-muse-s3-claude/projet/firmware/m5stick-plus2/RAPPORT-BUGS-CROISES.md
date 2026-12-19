# Rapport d'analyse — bugs et incohérences du firmware M5StickC Plus2

**Périmètre :** `firmware/m5stick-plus2/` (état local du 16/12/2026, incluant M4.5, M5, M6).
**Méthode :** lecture statique du code et des docs locales, recoupement avec le SDK amont épinglé `facebookincubator/muse-gadget-sdk@5e011153dca517d7f75ac530ab868f083f38880d`, NimBLE `6330413d856dd5427c14a3570e09b2e114d38c53`, ESP-IDF 6.0.x, spécification Bluetooth Core, et exécution des tests hôtes Python disponibles.
**Limites :** aucun build ESP-IDF ni test matériel n'a été fait ici. Les constats sont classés **Fait vérifié** (preuve locale ou web directe) ou **Hypothèse** (à confirmer sur carte). Les mesures terrain citées proviennent de `TESTS.md` / `DIAGNOSTIC-IOS.md` (relevés existants, non rejoués).

---

## 1. Synthèse

| ID | Gravité | Sujet | Statut |
|----|---------|-------|--------|
| F1 | Haute | M6 : commentaire/print « narrowband CVSD » mais `CONFIG_BT_HFP_WBS_ENABLE=y` (wideband mSBC) | Fait vérifié |
| F2 | Haute | Profils avec headset (`plus2_headset.py`, M3-BT→M4.5) forcent `BT_BLE_ENABLED=n` + `BR_EDR_ONLY` → plus de BLE donc plus d'app mobile sur ces images | Fait vérifié |
| F3 | Moyenne | Le retry `EAGAIN` de `plus2_adv.py` (M2.1) n'est pas dans l'image M2 flashée ni réappliqué par la chaîne M6 | Fait vérifié (code/scripts) |
| F4 | Moyenne | M6 absent de `prepare.sh` / `compare.sh` : non reproductible par la chaîne de profils officielle, seulement par `M6=1 build-allinone.sh` | Fait vérifié |
| F5 | Moyenne | Scan Wi-Fi bloquant `esp_wifi_scan_start(...,true)` et 0 AP au premier scan post-boot (A/B/C ; 2 AP en D/E) | Fait (mesures) + hypothèse |
| F6 | Moyenne | iOS : déconnexion 269–325 ms, `reason=531` (HCI 0x13), MTU 23, `notify=0` — aucune écriture Link ; Android OK | Fait (logs) ; cause racine non localisée |
| F7 | Moyenne | Shim `nimble_compat.c` : pas de gestion du MTU préféré / pas de `esp_ble_gap_stop_advertising()` sur connexion, mapping d'erreurs et d'événements approximatif | Fait vérifié (code) ; impact runtime hypothèse |
| F8 | Basse | M6 : `quiet_tick` saute `xQueueOverwrite`/`xTaskDelayUntil` → UI non rafraîchie pendant `busy` | Fait vérifié |
| F9 | Basse | Mémoire interne très tendue (≈34,8 Ko libres), 3 échecs « Out of memory », `SPIRAM_MALLOC_ALWAYSINTERNAL=1024` | Fait (logs/config) |
| F10 | Basse | Revue de `orb_worker.h` / `orb_budget.h` : `xQueueOverwrite` puis `submit()` qui `xQueuePeek` sans consommer ; `forecast` global sans atomique | Hypothèse de course |
| F11 | Info | `radio_test.h` : `BLE_UUID128_DECLARE` dans des initialiseurs **compile bien** (macro = expression pointeur vers littéral composé) | Faux positif écarté |

---

## 2. Findings détaillés

### F1 — M6 : « narrowband CVSD » annoncé, wideband mSBC activé

- **Preuve locale :**
  - `plus2_m6.py:177` : `#    "HFP AG over HCI, outgoing SCO link drops data"). Narrowband CVSD, 8 kHz,`
  - `plus2_m6.py:180-181` : retire `CONFIG_BT_HFP_WBS_ENABLE` puis ré-ajoute `CONFIG_BT_HFP_WBS_ENABLE=y` (« wideband HFP back on »).
  - `plus2_m6.py:182` : `print('plus2_m6: HFP narrowband CVSD')`.
  - Image M6 : `images-claude/Muse-Plus2-M5-toutenun-M6.sdkconfig` contient `CONFIG_BT_HFP_WBS_ENABLE=y` et `CONFIG_BT_HFP_AUDIO_DATA_PATH_HCI=y`.
  - Cohérence interne : `plus2_m6.py:220` redimensionne l'anneau à `HF_SAMPLES=2400` avec le commentaire `150 ms at 16 kHz` — donc l'auteur dimensionne bien pour du 16 kHz (WBS), alors que le texte dit 8 kHz.
- **Analyse :** la docstring et le print mentent sur le mode réel. Ce n'est pas qu'un problème de commentaire : WBS (mSBC, 16 kHz) change le débit SCO (2× plus de paquets eSCO par seconde) et le format attendu côté codec. La ligne 177 invoque d'ailleurs un bug de perte de données « SCO over HCI » pour justifier le narrowband, puis fait l'inverse.
- **Référence externe :** la spéc. HFP distingue codec CVSD (8 kHz, obligatoire) et mSBC (16 kHz, WBS) ; l'activation WBS dans ESP-IDF est bien `CONFIG_BT_HFP_WBS_ENABLE` (Bluedroid HFP AG). Le ticket ESP-IDF #3550 (`https://github.com/espressif/esp-idf/issues/3550`) décrit des dysfonctionnements audio HFP en SCO-over-HCI/PCM — cohérent avec la prudence du commentaire, mais ne justifie pas la contradiction.
- **Test discriminant :** `idf.py menuconfig` sur l'image M6 → vérifier `BT_HFP_WBS_ENABLE=y` ; log de connexion HFP (codec négocié, BRSF/BCS) ; mesurer `out_peak`/fréquence réelle (8 vs 16 kHz) côté `hf_push`.
- **Correctif proposé :** choisir explicitement. Si le narrowband est voulu → supprimer le ré-ajout WBS et remettre `HF_SAMPLES` à 1200 (75 ms à 8 kHz) ou 1600 (200 ms à 8 kHz) selon la latence cible, et corriger le commentaire. Si le wideband est voulu → corriger docstring/print en « wideband mSBC, 16 kHz » et valider sur la carte (risque de drops SCO).

---

### F2 — Les profils headset coupent le BLE : plus d'app mobile sur M3-BT→M4.5

- **Preuve locale :**
  - `plus2_headset.py:21` : `CONFIG_BT_BLE_ENABLED=n` ; `plus2_headset.py:23` : `CONFIG_BTDM_CTRL_MODE_BR_EDR_ONLY=y`.
  - `compare.sh:33` : vérifie justement `CONFIG_BTDM_CTRL_MODE_BR_EDR_ONLY=y` pour un des profils (`$b/sdkconfig`).
  - `plus2_allinone.py:28-32` remet `CONFIG_BT_BLE_ENABLED=y` (et nettoie les `BTDM_CTRL_MODE_*`) uniquement dans la chaîne all-in-one.
  - `build-allinone.sh:28` contrôle la liste `BTDM_CTRL_MODE_BTDM BT_BLE_ENABLED BT_CLASSIC_ENABLED ...` — cohérent avec le mode BTDM.
- **Analyse :** dans l'architecture ESP32 (BLE et BR/EDR partagent la même radio et le même contrôleur), le mode `BR_EDR_ONLY` désactive totalement le BLE. Toute image construite avec `plus2_headset.py` sans repasser par `plus2_allinone.py` ne peut plus être vue par l'app Muse (iOS/Android), ni servir de serveur GATT. Ce n'est un bug que si le profil est censé garder l'app ; c'est une régression fonctionnelle silencieuse dès que le headset est activé par défaut (M4.x).
- **Référence externe :** ESP-IDF — `CONFIG_BTDM_CTRL_MODE_BR_EDR_ONLY` restreint le contrôleur au Classic ; `CONFIG_BTDM_CTRL_MODE_BTDM` est requis pour la coexistence BLE + Classic. La coexistence Wi-Fi/BLE/Classic sur ESP32 est documentée avec des arbitrages de radio (`https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-guides/coexist.html`).
- **Test discriminant :** scanner BLE (nRF Connect / `plus2_adv.py`) autour d'une image M4.x : si absent → confirmé ; vérifier `.sdkconfig` de l'image flashée pour `CONFIG_BT_BLE_ENABLED`.
- **Correctif proposé :** si le double usage (headset + app) est requis, ne pas passer en `BR_EDR_ONLY` ; rester en `BTDM` avec `BT_BLE_ENABLED=y` et arbitrer la coexistence (limiter `BTDM_CTRL_BLE_MAX_CONN=1`, publicité espacée). Sinon, documenter dans `README.md` que les profils headset sont « sans app ».

---

### F3 — Le correctif de retry `EAGAIN` (M2.1) n'est pas propagé

- **Preuve locale :**
  - `plus2_adv.py:14` : commentaire `// NimBLE 6330413: ble_gap_conn_broken emits EAGAIN before deleting`.
  - `plus2_adv.py:28` : `if (status!=BLE_HS_EAGAIN) {`.
  - Aucune occurrence de `EAGAIN` dans `plus2_allinone.py`, `plus2_headset.py`, `plus2_m6.py` (grep sur `*.py,*.sh` : seuls `plus2_adv.py`, `test_adv.py`).
- **Référence externe :** dans NimBLE `6330413…`, `ble_gap.c` émet un événement de connexion avec `BLE_HS_EAGAIN` avant de détruire la connexion (« allows applications to restart advertising »), et `ble_hs.h` définit `#define BLE_HS_EAGAIN 1`. Sans le test, un `gap_event_cb` qui relance la publicité sur tout événement de connexion non nul peut appeler `ble_gap_adv_start` trop tôt et recevoir `EALREADY`/`EBUSY`, laissant la carte non annoncée.
- **Analyse :** l'image M2 flashée (d'après `TESTS.md`) ne contient pas ce patch ; M6 non plus. Le patch est donc une correction connue mais non déployée.
- **Test discriminant :** sur carte, provoquer une collision de connexion (deux centraux qui se connectent simultanément) et observer `adv_start rc` dans les logs ; ou vérifier la présence du patch dans le source construit.
- **Correctif proposé :** intégrer `plus2_adv.py` à la chaîne all-in-one/M6 (avant M6), ou dans `sdk-ref/ble_server.c` gérer `BLE_HS_EAGAIN`/`EALREADY` avec un retry différé.

---

### F4 — M6 hors de la chaîne de profils (`prepare.sh` / `compare.sh`)

- **Preuve locale :** `compare.sh` et `prepare.sh` ne référencent pas M6 (constat de lecture) ; `build-allinone.sh` gère `M6=1` et appelle `plus2_m6.py` (variable locale `M6`).
- **Impact :** les images M6 ne sont ni reproductibles ni comparées par les scripts habituels ; les contrôles d'intégrité de `compare.sh` (dont la vérification de mode radio) ne s'appliquent pas.
- **Correctif proposé :** ajouter un profil `M6` dans `prepare.sh`/`compare.sh` et vérifier dans `build-allinone.sh` les invariants (WBS, mode BTDM, taille des buffers).

---

### F5 — Scan Wi-Fi bloquant et 0 AP au premier scan

- **Preuve locale :**
  - `radio_test.h:63-72` : 3 scans successifs avec `esp_wifi_scan_start(&sc, true)` (bloquant), dont un actif min 100/max 300 ms et un passif 300 ms ; affichage `RADIO scan=i rc= ms= aps=`.
  - `TESTS.md` : variantes A/B/C → 0 AP au boot ; D/E → 2 AP (le deuxième scan retrouve 2 réseaux en 6 229 ms).
  - `protect_scan.py` reporte la veille (`SCAN_REFRESH_RUNNING`) pendant le scan.
- **Analyse / hypothèse :** `esp_wifi_scan_start(..., true)` bloque la tâche appelante jusqu'à la fin du scan. Si le scan est lancé trop tôt après `esp_wifi_start()` (ou avant que l'événement STA_START/MAC ne soit traité), le premier scan peut renvoyer 0 AP. C'est un motif documenté côté ESP (voir ticket esp-hosted-mcu #270 : scan lancé immédiatement après `esp_wifi_start()` → 0 AP, `Timeout waiting for Resp for [Req_GetMACAddress]`). Sur ESP32 sans RPC le mécanisme diffère, mais l'ordre « attendre `WIFI_EVENT_STA_START` / `IP_EVENT_STA_GOT_IP` avant de scanner » reste la règle ESP-IDF (`https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-guides/wifi.html`, `esp_wifi_scan_start`).
- **Référence externe :** doc ESP-IDF `esp_wifi_scan_start` (bloquant si `block=true`), et recommandation de ne pas appeler les API Wi-Fi avant l'événement de démarrage.
- **Test discriminant :** varier l'ordre : (a) scan après attente de `WIFI_EVENT_STA_START` + 200 ms, (b) scan non bloquant avec callback `WIFI_EVENT_SCAN_DONE`, (c) 3 scans consécutifs. Comparer `aps` et `ms`.
- **Correctif proposé :** passer en mode non bloquant (comme Arduino), attendre `WIFI_EVENT_SCAN_DONE`, et ne pas lancer le scan avant `STA_START` (ou ajouter un court délai). Vérifier aussi `esp_wifi_set_ps(WIFI_PS_NONE)` pendant le scan si la latence BLE/coexistence compte.

---

### F6 — iOS : déconnexion ~300 ms, MTU 23, aucune écriture Link

- **Preuves locales (mesures existantes) :**
  - `TESTS.md:13` : « En C, la liaison dure 269 ms. MTU 23, aucun événement MTU, aucun abonnement et aucune lecture ou écriture dans les compteurs Link. Motif NimBLE 531 (0x213, fin demandée par le pair). »
  - `TESTS.md:27` : « Sur C avec l'iPhone, aucune souscription ni écriture Link avant déconnexion… Le motif 531 apparaît aussi après la session réussie. »
  - `TESTS.md:25` : Android sur E : « Après une liaison de 325 ms fermée avec le motif 531, la suivante dure 57 172 ms, négocie une MTU de 256, active les notifications et transmet pairing_client_hello puis pairing_confirmed. »
  - `DIAGNOSTIC-IOS.md:8-9` : `reason=531 mtu=23 notify=0`.
- **Analyse :**
  - `531 = 0x200 + 0x13` : `BLE_HS_HCI_ERR(0x13)` = *Remote User Terminated Connection* (spec Bluetooth Core, Vol 1 Part F / HCI Error Codes : `0x13`). C'est donc le **central (iPhone)** qui ferme la connexion, pas le firmware.
  - Le même 531 précède une session Android réussie → 531 n'est pas en soi un bug firmware. Ce qui distingue iOS : aucune découverte/écriture avant la fermeture (l'app ou CoreBluetooth abandonne avant le premier échange GATT), MTU jamais négociée (iOS déclenche normalement un échange MTU juste après connexion ; ici la connexion dure moins que le temps d'échange ou l'app se déconnecte avant).
  - Pistes non tranchées : (1) l'app iOS exige une caractéristique/service ou un champ de publicité (UUID `0xFFFF` + octet flags, nom complet en scan response — voir `TESTS.md:87`) et abandonne ; (2) cache GATT / robust caching (LL 5.1+, Android) — le service Database Hash `0x2B2A` est conditionné à `CONFIG_MUSE_GATT_DBHASH` (`gatt_dbhash.h`), mais iOS n'impose pas le robust caching et l'ESP32 est LL 4.2 ; (3) un état de sécurité/appairage iOS (bond) qui échoue avant le premier ATT. Les issues amont #99 (pas de découverte) et #101 (boucle après `get_device_info`, cause `network_ready=false`, ~40–44 s) décrivent des symptômes voisins côté SDK.
- **Références externes :**
  - Spec Bluetooth Core, HCI Error Codes : `0x13` = Remote User Terminated Connection ; GATT : *Database Hash* / *Service Changed* pour le cache (`https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-54/out/en/host/generic-attribute-profile--gatt-.html`).
  - Issues amont : `https://github.com/facebookincubator/muse-gadget-sdk/issues/99`, `/issues/101` ; suivi local : `https://github.com/gat45/muse-spyke-orbe/issues/3`.
  - Exemple de log NimBLE avec `reason=531` : `https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-guides/ble/get-started/ble-connection.html`.
- **Test discriminant :** capture CoreBluetooth côté iOS (état du central, services découverts, callback `didDisconnectPeripheral` et `error`) synchronisée avec `monitor.py` (filtrer `link.ble`, `disconnect reason`, `mtu=`). Comparer avec un central tiers (nRF Connect iOS) pour séparer « app Muse iOS » de « pile iOS ». Tester avec un appairage effacé et avec `CONFIG_MUSE_GATT_DBHASH=y`.
- **Correctif proposé :** d'abord instrumenter (logs `connected`/`disconnect`/`mtu`/`subscribe` horodatés côté carte + logs app iOS). Vérifier que les champs de publicité (UUID, nom en scan response, octet flags) et la table GATT correspondent exactement à ce que l'app attend ; vérifier la politique de sécurité (Bond/Just Works) pour iOS. Ne pas modifier le partage des services GATT à l'aveugle (cf. `TESTS.md:33` : aucun ajout iOS dans les 8 variantes de `ble_server.c`).

---

### F7 — Shim `nimble_compat.c` : écarts avec NimBLE

- **Preuves locales (`allinone/nimble_compat/nimble_compat.c`) :**
  - `l.471-472` : `ble_gap_adv_start` renvoie `BLE_HS_EALREADY` si `s_adv_on`, `BLE_HS_EBUSY` si une connexion existe ; `l.484` : si `esp_ble_gap_start_advertising` échoue, renvoie `BLE_HS_EUNKNOWN` (pas `EAGAIN`/`EALREADY`), donc un appelant qui ne retente que sur `EAGAIN` (cf. F3) s'arrête.
  - `l.816` : sur `ESP_GATTS_CONNECT_EVT`, `s_adv_on = false` sans appeler `esp_ble_gap_stop_advertising()` — repose sur l'arrêt implicite par le contrôleur Bluedroid.
  - `l.835-844` : `ESP_GATTS_MTU_EVT` mappe l'événement, mais aucune fonction `ble_att_set_preferred_mtu` / `ble_gattc_exchange_mtu` n'est fournie dans le shim (grep : aucune occurrence). Un serveur Muse qui demanderait la MTU via l'API NimBLE ne la demande donc pas sur Bluedroid ; la MTU ne monte que si le central initie l'échange.
  - `l.828` : `e.disconnect.reason = BLE_HS_HCI_ERR(p->disconnect.reason)` — mapping correct pour 531 (0x13 → 0x200+0x13), cohérent avec les logs.
  - `l.923-930` : refus de start advertising → `ADV_COMPLETE` avec `BLE_HS_ECONTROLLER` ; le `ble_server.c` amont ne relance sur `ADV_COMPLETE` que si `reason == BLE_HS_ETIMEOUT` (`sdk-ref/ble_server.c:1206-1212`). Donc si le contrôleur refuse la publicité (ex. `ESP_BT_STATUS` non-0 pendant une coexistence), `start_advertising` n'est pas rappelé et la carte devient silencieuse. C'est une hypothèse plausible de non-availability transitoire.
- **Références externes :** sémantique NimBLE `BLE_HS_EAGAIN`/`EALREADY` (`ble_hs.h`), `ble_gap_conn_broken` (`ble_gap.c`, commit `6330413…`) ; comportement Bluedroid des événements `ESP_GATTS_CONNECT_EVT`/`MTU_EVT`.
- **Test discriminant :** logguer les retours de `esp_ble_gap_start_advertising` et l'événement `ADV_START_COMPLETE` ; vérifier dans `ble_server.c` si un refus transitoire est retenté.
- **Correctif proposé :**
  - mapper les refus de start advertising sur `BLE_HS_EAGAIN`/`EALREADY` selon le code, ou rappeler `start_advertising()` également sur `ADV_COMPLETE` non-timeout avec backoff ;
  - exposer `ble_att_set_preferred_mtu` via `esp_ble_gatt_set_local_mtu` et déclencher l'échange ;
  - appeler explicitement `esp_ble_gap_stop_advertising()` sur connexion si nécessaire.

---

### F8 — M6 : « SNN interrupt » saute le réveil de l'UI

- **Preuve locale :** `plus2_m6.py:40-41` insère `if(busy && (quiet_tick++ & 3)) { vTaskDelay(20); continue; }` avant `xQueueOverwrite` / `xTaskDelayUntil`.
- **Analyse :** pendant `busy`, 3 ticks sur 4 sautent la publication vers l'UI et le `vTaskDelayUntil`, remplacé par un délai fixe de 20 ms. Conséquence : cadence non déterministe et écran/queue non mis à jour 3 fois sur 4 ; le budget CPU est bien libéré (but du patch), mais le contrat de la boucle (cadence, `xQueueOverwrite` pour la dernière trame) est rompu. `xQueueOverwrite` sur queue de taille 1 conserve la dernière valeur, donc pas de perte définitive, mais l'UI peut afficher un état figé jusqu'à 80 ms.
- **Correctif proposé :** déplacer le saut après la publication de la trame (garder `xQueueOverwrite` et `vTaskDelayUntil` à chaque itération, ne sauter que le calcul lourd), ou documenter que l'UI est volontairement gelée pendant `busy`.

---

### F9 — Pression mémoire interne

- **Preuves locales :** `TESTS.md`/logs : ~34 788 / 34 816 octets internes libres en ligne ; 3 échecs « Out of memory » à la connexion (M5) ; `plus2_m6.py:5-9` documente le manque de PSRAM après une note hors ligne de 480 Ko ; `sdkconfig` : `CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=1024`.
- **Analyse :** la marge est de quelques dizaines de Ko sur un tas interne partagé Wi-Fi + BT + affichage + audio. `SPIRAM_MALLOC_ALWAYSINTERNAL=1024` envoie en PSRAM toute allocation > 1 Ko, mais les petites allocations et les buffers DMA (Wi-Fi/BT) restent internes ; la fragmentation suffit à faire échouer une connexion. M6 retire le buffer de note (480 Ko) pour cette raison.
- **Référence externe :** doc ESP-IDF PSRAM (`CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL`, `CONFIG_SPIRAM_USE_MALLOC`) ; M5StickC Plus2 = ESP32-PICO-V3-02 avec 8 Mo flash embarqué (retour de bring-up : `https://github.com/dougborg/AirHound/blob/main/docs/m5stickc-bringup.md`).
- **Test discriminant :** mesurer `heap_caps_get_free_size(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT)` et le plus grand bloc avant/après chaque connexion et avant/après scan ; instrumer les échecs d'allocation (hooks `malloc` ou `heap_caps`).
- **Correctif proposé :** pré-allouer les buffers critiques au boot, éviter les allocs dynamiques dans les callbacks GAP/GATTS, abaisser la priorité/faire `vTaskDelay` pendant les pics, ou déplacer les gros buffers en PSRAM avec `heap_caps_malloc(..., MALLOC_CAP_SPIRAM)`.

---

### F10 — Concurrence `orb_worker.h` / `orb_budget.h`

- **Preuves locales :** `orb_worker.h` : `xQueueOverwrite` puis `submit()` fait un `xQueuePeek` sans consommer ; `forecast` global partagé entre UI et worker sans atomique/verrou.
- **Statut :** hypothèse de course. `xQueueOverwrite` sur une queue de longueur 1 est atomique pour l'écriture, et `xQueuePeek` relit l'élément sans le retirer : un consommateur peut relire plusieurs fois la même trame ou manquer une transition, sans corruption mémoire. `forecast` non protégé peut être déchiré si le type dépasse le mot natif.
- **Test discriminant :** relire la structure `forecast` (taille, type) ; instrumenter les lectures concurrentes (assert si incohérence) ; test sous stress.
- **Correctif proposé :** `xQueueReceive` pour consommer, ou compteur de génération ; `_Atomic`/portMUX pour `forecast` si > 4 octets.

---

### F11 — Faux positif écarté : `radio_test.h` et `BLE_UUID128_DECLARE`

- **Vérification :** dans esp-nimble `6330413…`, `nimble/host/include/host/ble_uuid.h:168-169` :
  `#define BLE_UUID128_DECLARE(uuid128...) ((ble_uuid_t *) (&(ble_uuid128_t) BLE_UUID128_INIT(uuid128)))`.
  C'est une **expression pointeur** vers un littéral composé, valide dans un initialiseur statique. `PROBE_UUID(n)` passe `n` (1 ou 2) comme premier octet du tableau de 16 octets, donnant deux UUID 128 distincts. `radio_test.h:15-20,45` compile donc. **Pas un bug.**
- **Reste :** `radio_test.h` n'est pas documenté dans la chaîne de profils ; à vérifier s'il est encore compilé/testé (silence dans `prepare.sh`/`compare.sh`).

---

## 3. Références externes utilisées

| Source | Usage |
|--------|-------|
| SDK Muse `5e011153…` (`raw.githubusercontent.com/facebookincubator/muse-gadget-sdk/5e011153dca517d7f75ac530ab868f083f38880d/…`) | `ble_server.c`, `wifi_mgr.c` (scan, PS), `gatt_dbhash.h` — référence du comportement amont |
| Issues Muse SDK [#99](https://github.com/facebookincubator/muse-gadget-sdk/issues/99), [#101](https://github.com/facebookincubator/muse-gadget-sdk/issues/101) | Symptômes iOS : pas de découverte ; boucle `get_device_info` (~40–44 s) liée à `network_ready=false` |
| Issue suivi [#3](https://github.com/gat45/muse-spyke-orbe/issues/3) | Contexte projet local |
| esp-nimble `6330413…` `ble_gap.c`, `ble_hs.h`, `ble_uuid.h` | `BLE_HS_EAGAIN`, `ble_gap_conn_broken`, `BLE_UUID128_DECLARE` |
| Spec Bluetooth Core (GATT, HCI error codes) | `0x13` Remote User Terminated Connection ; Database Hash / robust caching |
| Doc ESP-IDF : `ble-connection.html`, `wifi.html`, `coexist.html`, PSRAM | Logs `reason=531`, `esp_wifi_scan_start` bloquant, mode BTDM vs BR_EDR_ONLY, PSRAM |
| esp-idf #3550, esp-hosted-mcu #270 | Contexte pertes audio SCO over HCI ; scan immédiat après `esp_wifi_start` → 0 AP |
| `https://github.com/dougborg/AirHound/blob/main/docs/m5stickc-bringup.md` | Matériel M5StickC Plus2 (ESP32-PICO-V3-02, 8 Mo) |

---

## 4. Tests hôtes exécutés

- `python bluetooth/check_patch_chain.py .` → `OK` pour `plus2_headset.py`, `plus2_mic.py`, `plus2_reconnect.py`, `plus2_quiet.py`, `plus2_keys.py`, `plus2_route.py`, `plus2_exclusive.py`, puis « Unnamed device, HFP and A2DP reconnect, explicit cancel, retry exhaustion OK ». **Les ancres de patch sont donc valides sur l'état local.**
- `python bluetooth/test_route.py` → « Muse audio route OK, 100 blocks, volume, mute, overrun and fallback ».
- `python bluetooth/test_recovery.py` attend un argument (chemin du dépôt) : à lancer avec `python bluetooth/test_recovery.py <racine SDK>` ; non exécuté faute de cible dans ce workspace.

---

## 5. Ce qui n'est pas prouvé / à faire sur carte

1. **Cause racine iOS** : identifier qui envoie le HCI Disconnect (app Muse iOS vs CoreBluetooth) via logs app + carte synchronisés. Les issues #99/#101 et les logs locaux ne permettent pas de trancher.
2. **Refus de publicité transitoire** dans `nimble_compat.c` (F7) : observer `esp_ble_gap_start_advertising`/`ADV_START_COMPLETE` sous charge Wi-Fi + Classic.
3. **Scan Wi-Fi (F5)** : reproduire l'ordre exact (scan immédiat vs après `STA_START`) sur la carte.
4. **M6 audio (F1)** : confirmer le codec effectivement négocié et l'absence de drops SCO en WBS.
5. **Concurrence `forecast` (F10)** : confirmer le type/taille et la présence effective d'une course.
