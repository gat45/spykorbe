# Angles morts — audit critique du portage `orbe-optimise`

**Date :** 16 décembre 2026
**Objet :** recenser, prouver et corriger (ou documenter comme limite) les failles non vérifiées de la livraison v1.
**Statut du document :** vivant — mis à jour au fur et à mesure de l'audit.

Légende : ✅ corrigé et testé · 🟡 corrigé partiellement / limite documentée · ❌ non corrigé / limite assumée · 🔎 en cours.

---

## Synthèse

| # | Angle mort | Gravité | Statut |
|---|------------|---------|--------|
| A1 | Mauvaise source de référence : base `plus2_hfp.c` au lieu de la version générée M4.5 | majeure | ✅ |
| A2 | Chaîne de patchs Python cassée par le remplacement de `plus2_hfp.c` ; README faux | majeure | 🟡 |
| A3 | Tuple `esp_hf_ag_cind_response` incomplet (7 valeurs) | moyenne | ✅ |
| A4 | Tampons PCM hors PSRAM dans le port | moyenne | ✅ |
| A5 | `esp_hf_ag_unknown_at_send` : chaîne au lieu de `NULL` | faible | ✅ |
| A6 | Adaptateur ESP-IDF jamais compilé | majeure | ✅ |
| A7 | Tests manquants et couche app divergente de `orb_worker.h` | majeure | ✅ |
| A8 | Preuve REA sur la base, pas sur M4.5 | moyenne | ✅ |
| A9 | API HFP AG supprimée du header public ESP-IDF 6.0.3 | majeure | ✅ (adaptateur V2) / 🟡 (original) |
| A10 | `orb_world_device.h` original incohérent (`world.deferred`) | faible | 🟡 |

**Bilan :** 7 angles morts corrigés et couverts par test/compilation/REA (A1, A3, A4, A5, A6, A7, A8), A9 corrigé côté port et documenté côté original, limites documentées (A2 injection dans `prepare.sh` ; A9 branche V2 non exécutée sur carte ; A10 fichier reliquat). Aucune source d'origine modifiée. CTest final : **9/9 PASS**.

---

## A1 — Mauvaise source de référence (base au lieu de M4.5 généré) — ✅

**Constat.** La v1 portait `m5stick-plus2/bluetooth/plus2_hfp.c` (7 516 o, base pré-patchs). Le firmware réellement préparé par `prepare.sh M4.5` utilise `bluetooth/generated-M4.5-muse-spyke-orbe-claude/plus2_hfp.c` (11 230 o), qui ajoute route, clés casque, compteurs quiet, VR, CLCC appel actif.

**Preuves.**
- `m5stick-plus2/prepare.sh` : chaîne `M4.5 → M4.4 → M4.3 → M4.2 → M4.1 → M4-HFP → M3-BT` appliquant `plus2_mic.py`, `plus2_reconnect.py`, `plus2_quiet.py`, `plus2_keys.py`, `plus2_route.py`, `plus2_exclusive.py`.
- `bluetooth/generated-M4.5-muse-spyke-orbe-claude/plus2_hfp.c` : `plus2_route_set/get`, `plus2_take_key`, `ESP_HF_VOLUME_CONTROL_EVT`/`ATA`/`CHUP`/`BVRA`/`DIAL`, `vra_control`, `muse_state_nudge`, timeouts `sco_ms >= 1500 ms`, `CLCC` index 1 puis 0, compteurs `tx_nonzero/tx_loud/tx_peak`, stats 3 lignes.

**Correction.** `drivers/hfp/hfp_ag.h` et `hfp_ag.c` réécrits pour reproduire M4.5 (namespace, vtable, ops `vra_control`, `nudge`, `route`, événements volume/ATA/CHUP/BVRA/DIAL, `sco_ms/start_ms/stop_key`). Scénarios M4.5 ajoutés à `tests/test_hfp_state.c` (`scenario_m45_route`, `scenario_m45_keys`, `scenario_m45_quiet`) : 10 scénarios, 0 échec.

---

## A2 — Chaîne de patchs / README — 🟡

**Constat.** `plus2_mic.py`, `plus2_quiet.py`, `plus2_keys.py`, `plus2_route.py`, `plus2_exclusive.py` éditent `components/muse/plus2_hfp.c` par ancres exactes et `bluetooth/check_patch_chain.py` rejoue la chaîne complète. Remplacer ce fichier par `hfp_ag.c` casse la chaîne ; l'affirmation v1 du README (« la chaîne plus2_mic.py / plus2_m6.py continue de fonctionner ») est fausse pour les profils qui patchent HFP.

**Correction apportée.** L'adaptateur `hfp_platform_esp.c` expose les mêmes symboles que `plus2_hfp.h` M4.5 (`plus2_hfp_*`, `plus2_take_key`, `plus2_route_set/get`), donc les appelants (headset/route/worker) n'ont pas à changer. Les patchs Python ne doivent **pas** être appliqués si `hfp_ag.c` remplace `plus2_hfp.c` : l'équivalent M4.5 est déjà dans le pilote.

**Limite restante.** Aucun script n'automatise l'injection de `orbe-optimise` dans `prepare.sh` (les sources d'origine ne sont pas modifiées). Documenté dans le README (§6, corrigé) et à traiter lors de l'intégration réelle : si `hfp_ag.c` remplace `plus2_hfp.c`, ne pas appliquer les patchs HFP de la chaîne ; sinon conserver la chaîne telle quelle.

---

## A3 — Tuple CIND incomplet — ✅

**Constat.** v1 : la vtable passait 6 valeurs et l'adaptateur forçait `held=0` en dur ; l'original appelle `esp_hf_ag_cind_response(addr, requested, 0, 1, 0, 0, battery, 0)` (7 indicateurs). Le mock v1 ne testait que la batterie.

**Preuve source.** `generated-M4.5-.../plus2_hfp.c` lignes 165–168 ; signature `esp_hf_ag_cind_response` sur ESP-IDF v6.0.3 (8 paramètres avec `remote_addr`, `call_held_status`).

**Correction.** `cind_response` porte désormais `call, call_setup, ntk, signal, roaming, battery, held`. Le mock enregistre la tuple complète (`mock_last_cind[7]`), testée hors appel `(0,0,1,0,0,4,0)` et en appel `call=1`.

---

## A4 — Tampons audio hors PSRAM — ✅

**Constat.** Original : `static EXT_RAM_BSS_ATTR int16_t mic[HF_SAMPLES], ear[HF_SAMPLES];` (6,4 Ko en PSRAM). v1 : tampons intégrés dans `hfp_ag_t`, donc en RAM interne.

**Correction.** `hfp_ag_attach_buffers()` + tampons `EXT_RAM_BSS_ATTR` dans `hfp_platform_esp.c` (`g_mic`, `g_ear`), appelés par `plus2_hfp_init()`.

---

## A5 — UNAT — ✅

**Constat.** L'original passe `NULL` à `esp_hf_ag_unknown_at_send` (réponse « ERROR » par défaut) ; v1 transmettait une chaîne. L'adaptateur v1 passait `NULL` en dur, d'où une divergence test/source.

**Correction.** `hfp_ag_unat_request(ag, addr)` n'a plus de paramètre chaîne et passe `NULL` ; le mock enregistre `(null)`, test vérifie `NULL`.

---

## A6 — Adaptateur ESP-IDF non compilé — ✅

**Constat.** `hfp_platform_esp.c` et `orbe_idf_main.cpp` n'avaient jamais été compilés.

**Correction.**
- `hfp_platform_esp.c` compile avec `-std=c11 -Wall -Wextra -Werror -DESP_PLATFORM` contre `bluetooth/host_stubs` (API historique) et contre `tests/idf_v603_stub` (signatures publiques ESP-IDF 6.0.3). Deux tests CTest : `adapter_stub_old`, `adapter_idf_v603`.
- Voir A9 pour l'API Voice over HCI.
- `orbe_idf_main.cpp` reste un squelette non compilé (limite documentée dans le README).

---

## A7 — Tests manquants et divergences de la couche app — ✅

**Constats.**
1. Aucun test d'équivalence pour `Forecast` (`forecast.h` vs `orbe_forecast.hpp`).
2. `world_equiv` sur une seule trace ; pas de fuzz différentiel.
3. `test_app.cpp` ne comparait pas `orbe_app.hpp` à `orb_worker.h` ; plusieurs divergences :
   - `observe_forecast` utilisait `now = {RAM/100000, DMA_BLOCK/524288, PSRAM/2097152}` alors que `observe_device()` original utilise `{us/100000, RAM/524288, PSRAM/2097152}` (canal 0 = temps de calcul, pas RAM) ;
   - pas de remise à zéro `forecast.loss/hold/samples` ni des métriques `world` à 128 ;
   - `world_context()` omettait `wifi_scanning → WM_SCAN` (prioritaire sur `WM_TRANSFER`) ;
   - `WM_COMPUTE` non plafonné à 1 000 000 dans l'échantillon monde ;
   - ordre `observe_forecast`/`observe_world` inversé par rapport au worker ;
   - `Forecast forecast;` non initialisé (UB : `samples` valait 32904 dans le test).
4. `test_budget.cpp` et `test_engine_equiv.cpp` ne couvraient pas d'entrées aléatoires.

**Corrections.**
- `tests/test_forecast_equiv.cpp` + `orig_forecast_core.c` : 4096 pas pseudo-aléatoires (plus extrêmes 0/1/1,5), 0 écart bit à bit.
- Fuzz différentiel monde : 20 000 échantillons aléatoires (phases, pas 0–1200 ms, enroulement) + comparaison d'état complet, 0 écart.
- Fuzz différentiel moteur : 2 000 pas aléatoires, 0 écart.
- `orbe_app.hpp` aligné sur `orb_worker.h` (mapping forecast, `wifi_scanning`, reset 128, cap compute, ordre, `Forecast{}`).
- `test_app.cpp` vérifie le mapping `forecast.prev`, `WM_TRANSFER`/`WM_SCAN`, les rapports 128.
- CTest : 9/9 PASS.

**Limite restante.** `orbe_app.hpp` ne fournit pas les champs UI de `OrbView` (`potential`, `active[200]`, `charge[200]`) ni la planification NVS/sauvegarde complète du worker ; seuls `snapshot` minimal, `should_save()` et les compteurs sont portés.

---

## A8 — Preuve REA sur la mauvaise version — ✅

**Constat.** Bundles v1 : `hfp-original.rea.json` (base) et `hfp-port.rea.json` (32 records incluant la session originale). Aucune preuve sur M4.5.

**Correction.** Nouvelles sondes M4.5 compilées `-O1 -g` et exécutées sans échec (`0 failure(s)` pour chacune) :
- `rea/probes/hfp_original_m45.exe` — SHA-256 `5f3da7ffbc61dd5b5205c0cdc91f13117f31a9b9509fe3a12cab6c4bcda210bc` (source M4.5 générée, via `tests/probe_m45_original.c`) ;
- `rea/probes/hfp_port_m45.exe` — SHA-256 `a4fa51e79797fa52bd3e70f33e8a56eb9ab344964328b18ac00d1f4a1892f142` (port C11 + mock M4.5).

Passe REA refaite sur copies `E:\temp\opencode\orbe_rea\orbe-opt-hfp-*-m45.exe` (REA refuse `H:\`) :
- `rea/evidence/hfp-original-m45.rea.json` : 45 enregistrements, 2 877 506 o ;
- `rea/evidence/hfp-port-m45.rea.json` : 62 enregistrements, 4 129 875 o.

Procédures analysées : `plus2_route_set/get`, `plus2_take_key`, `plus2_hfp_stats/init/select/cancel/call/busy/tick/read/write/flush`, `event` côté original ; `hfp_ag_route_set/get`, `hfp_ag_take_key`, `hfp_ag_init/attach_buffers/fill_stats/stats_log/select/cancel/call/busy/tick/slc_state/audio_state/volume_control/ata/chup/bvra/dial/cind/ind/cops/clcc/unat/read/write/flush`, `incoming`, `outgoing` côté port. Détail et adresses dans `rea/REA-DRIVERS.md` (mis à jour). Les bundles v1 restent comme historique.

---

## A9 — API HFP AG supprimée du header public ESP-IDF 6.0.3 — ✅ adaptateur / 🟡 original

**Constat (source Internet vérifiée).**
- ESP-IDF **v5.4.2** `components/bt/host/bluedroid/api/include/api/esp_hf_ag_api.h` déclare `esp_hf_ag_register_data_callback()` et `esp_hf_ag_outgoing_data_ready()`.
- ESP-IDF **v5.5.2, v6.0.0, v6.0.2, v6.0.3** ne les déclarent plus ; seule l'API Voice over HCI subsiste : `esp_hf_ag_register_audio_data_callback(esp_hf_ag_audio_data_cb_t)`, `esp_hf_ag_audio_buff_alloc/free()` et `esp_hf_ag_audio_data_send(sync_conn_hdl, audio_buf)`. L'implémentation des anciennes fonctions reste dans `esp_hf_ag_api.c` sous `#if (BTM_SCO_HCI_INCLUDED == TRUE)` mais sans prototype public.
- L'original M4.5 `plus2_hfp.c` appelle les anciennes fonctions : avec le header 6.0.3 et `-Werror=implicit-function-declaration` (GCC récent), **la source M4.5 ne compile pas** contre ESP-IDF 6.0.3 public sans déclarations supplémentaires. Le stub hôte `bluetooth/host_stubs/esp_hf_ag_api.h` masque ce problème (il redéclare les anciennes fonctions).

**Correction dans le port.** `hfp_platform_esp.c` a deux branches :
- `ORBE_HFP_IDF_AUDIO_V2` (IDF ≥ 5.5) : `esp_hf_ag_register_audio_data_callback(on_audio_data)` ; à chaque trame reçue, le callback transmet au pilote, libère le tampon, alloue une trame sortante (`preferred_frame_size`), appelle le callback `tx` du pilote et envoie via `esp_hf_ag_audio_data_send()` ;
- branche historique (IDF ≤ 5.4 / stub hôte) inchangée.
Compilation vérifiée dans les deux branches avec `-Werror`.

**Limites.**
- La branche V2 n'a pas été exécutée sur matériel/ESP-IDF réel ; le rythme exact (un paquet sortant par paquet entrant) et la propriété du tampon après `audio_data_send` restent à valider sur carte.
- L'original M4.5, lui, n'a pas été modifié (interdiction) : si le firmware est bien construit avec l'ESP-IDF 6.0.3 public, il faut ajouter ces prototypes ou migrer vers l'API V2. À vérifier dans l'environnement de build réel (WSL local = checkout IDF v5.4, pas 6.0.3).

---

## A10 — `orb_world_device.h` original incohérent — 🟡

**Constat.** `m5stick-plus2/orb_world_device.h` (non inclus par les sources actuelles) référence `world.deferred` alors que `OrbWorld` (`orb_world.h`) n'a pas ce champ (le compteur est la variable globale `world_deferred`). Preuve : `orb_world.h:43` vs `orb_world_device.h` dans le bloc de rapport `world scored=...`. Ce fichier est probablement un reliquat non compilé ; il n'a pas été utilisé comme référence pour le port (le port suit `orb_world.h`, `orb_worker.h`, `muse_pixel.c`).

---

## Fichiers modifiés / ajoutés par cet audit

- `drivers/hfp/hfp_ag.h`, `hfp_ag.c`, `hfp_platform_esp.c`
- `app/orbe_app.hpp`
- `tests/mock_hfp_platform.h/.c`, `test_hfp_state.c`, `test_app.cpp`, `test_engine_equiv.cpp`, `test_world_equiv.cpp`
- `tests/test_forecast_equiv.cpp`, `tests/orig_forecast_core.c`, `tests/probe_m45_original.c`
- `tests/idf_v603_stub/esp_hf_ag_api.h`, `esp_idf_version.h`
- `CMakeLists.txt`, `rea/probes/hfp_original_m45.exe`, `rea/probes/hfp_port_m45.exe`, `rea/evidence/hfp-original-m45.rea.json`, `rea/evidence/hfp-port-m45.rea.json`
- `ANGLES-MORTS.md`, `rea/REA-DRIVERS.md`, `README.md`
