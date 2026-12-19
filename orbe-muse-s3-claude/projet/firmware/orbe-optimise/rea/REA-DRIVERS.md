# Preuve REA — pilote HFP Audio Gateway (M4.5)

**Date :** 16 décembre 2026
**Outil :** REA (Ghidra 12.2, provider PE x86-64 Windows) — session successivement ouverte sur les deux binaires ci-dessous.
**Objet :** vérifier par décompilation que le portage C11 `drivers/hfp/hfp_ag.c` reproduit la machine d'état du pilote d'origine **réellement préparé par `prepare.sh M4.5`** : `firmware/m5stick-plus2/bluetooth/generated-M4.5-muse-spyke-orbe-claude/plus2_hfp.c` (11 230 o), et non plus la base pré-patchs `bluetooth/plus2_hfp.c` (7 516 o) utilisée dans la v1.

> Les bundles v1 (`hfp-original.rea.json`, `hfp-port.rea.json`) restent dans `rea/evidence/` comme historique ; ils portaient sur la base. La preuve courante est celle des fichiers `*-m45.rea.json`.

---

## 1. Artefacts analysés

| Rôle | Sonde dans `rea/probes/` | SHA-256 | Taille |
|------|--------------------------|---------|--------|
| Original M4.5 (C généré) | `hfp_original_m45.exe` | `5f3da7ffbc61dd5b5205c0cdc91f13117f31a9b9509fe3a12cab6c4bcda210bc` | 220 672 o |
| Portage C11 M4.5 | `hfp_port_m45.exe` | `a4fa51e79797fa52bd3e70f33e8a56eb9ab344964328b18ac00d1f4a1892f142` | 267 264 o |

Harnais hôte x86-64 (pas du Xtensa) :

- `hfp_original_m45.exe` = `tests/probe_m45_original.c` qui définit `HAS_ROUTE`, inclut `m5stick-plus2/bluetooth/test_hfp_state.c`, lequel `#include` directement `generated-M4.5-muse-spyke-orbe-claude/plus2_hfp.c` (source d'origine non modifiée) + `bluetooth/host_stubs/`.
- `hfp_port_m45.exe` = `tests/test_hfp_state.c` + `tests/mock_hfp_platform.c` + `drivers/hfp/hfp_ag.c`.

Reconstruction (depuis `firmware/orbe-optimise/`) :

```powershell
gcc -std=c11 -g -O1 -I ..\m5stick-plus2\bluetooth\host_stubs -I ..\m5stick-plus2\bluetooth `
    tests\probe_m45_original.c -o rea\probes\hfp_original_m45.exe
gcc -std=c11 -g -O1 -I drivers\hfp -I tests tests\test_hfp_state.c tests\mock_hfp_platform.c `
    drivers\hfp\hfp_ag.c -o rea\probes\hfp_port_m45.exe
```

Exécution des deux sondes : `0 failure(s)` (original : 5 scénarios historiques ; port : 10 scénarios, dont les 5 scénarios M4.5 `at_requests`, `m45_route`, `m45_keys`, `m45_quiet` plus le scénario audio/AT étendu).

**Contrainte REA constatée :** Ghidra n'a pas admis les chemins sous `H:\` (`Read Windows path attributes failed [H:\, Win32 87]`). Les copies analysées sont dans `E:\temp\opencode\orbe_rea\orbe-opt-hfp-original-m45.exe` et `orbe-opt-hfp-port-m45.exe`. Le format `esp-flash-image` a aussi refusé les `.bin` ESP32 (pas de table de partitions vérifiable à `0x8000`).

Bundles de preuves exportés par REA :

| Bundle | Enregistrements | Taille |
|--------|-----------------|--------|
| `rea/evidence/hfp-original-m45.rea.json` | 45 | 2 877 506 o |
| `rea/evidence/hfp-port-m45.rea.json` | 62 | 4 129 875 o |

---

## 2. Correspondance des procédures (REA `search_procedures`)

| Original M4.5 (adresse Ghidra) | Portage C11 M4.5 (adresse Ghidra) |
|---|---|
| `plus2_route_set@0x140001470` | `hfp_ag_route_set@0x140003150` |
| `plus2_route_get@0x140001480` | `hfp_ag_route_get@0x140003160` |
| `plus2_hfp_stats@0x140001490` | `hfp_ag_fill_stats@0x140003170` / `hfp_ag_stats_log@0x140003200` |
| `plus2_take_key@0x1400014a0` | `hfp_ag_take_key@0x1400034a0` |
| `plus2_hfp_init@0x140001520` | `hfp_ag_init@0x140003050` / `hfp_ag_attach_buffers@0x1400030e0` |
| `event@0x140001540` | `hfp_ag_slc_state@0x140003a50`, `hfp_ag_audio_state@0x140003ad0`, `hfp_ag_volume_control@0x140003f90`, `hfp_ag_ata_response@0x140003fd0`, `hfp_ag_chup_response@0x140003ff0`, `hfp_ag_bvra_response@0x140004050`, `hfp_ag_dial_event@0x140004110`, `hfp_ag_cind_request@0x140004130`, `hfp_ag_ind_update@0x1400041c0`, `hfp_ag_cops_request@0x1400041e0`, `hfp_ag_clcc_request@0x140004200`, `hfp_ag_unat_request@0x1400042a0` |
| `plus2_hfp_select@0x1400017f0` | `hfp_ag_select@0x1400033e0` |
| `plus2_hfp_cancel@0x140001830` | `hfp_ag_cancel@0x140003450` |
| `plus2_hfp_call@0x140001870` | `hfp_ag_call@0x140003520` |
| `plus2_hfp_busy@0x1400018d0` | `hfp_ag_busy@0x1400035f0` |
| `plus2_hfp_tick@0x1400018e0` | `hfp_ag_tick@0x140003600` |
| `plus2_hfp_read@0x140001b60` | `hfp_ag_read@0x1400042b0` |
| `plus2_hfp_write@0x140001da0` | `hfp_ag_write@0x140004500` |
| `plus2_hfp_flush@0x140001ee0` | `hfp_ag_flush@0x140004640` |
| `incoming`/`outgoing` (statiques) | `incoming@0x140003c20`, `outgoing@0x140003d80` |

Les identifiants complets sont dans les bundles JSON (`evidence_id: ev_<64 hex>`). Les adresses diffèrent (deux binaires distincts) ; la correspondance est fonctionnelle.

---

## 3. Ce que la décompilation REA confirme (extraits)

### 3.1 `select` / `route` — garde d'unicité et routage

- Original (`plus2_hfp_select@0x1400017f0`) : `if (addr != NULL && !enabled && !slc) { peer = *addr; enabled = true; slc_connect(); }` ; `plus2_route_set/get` écrivent/lisent la variable de route (`ROUTE_LOCAL=0`, `ROUTE_HFP=1`, `ROUTE_MUSIC=2`).
- Portage (`hfp_ag_select@0x1400033e0`, `hfp_ag_route_set/get@0x140003150/0x140003160`) : même condition, même copie de `peer`, même remise à `false` de `enabled` si `slc_connect` échoue ; route dans `ag->route`.

### 3.2 `take_key` — clé casque avec fenêtre 1 500 ms

- Original (`plus2_take_key@0x1400014a0`) : prendre la clé si le casque est sélectionné et si `now_us() - key_ms >= 1 500 000 µs` (ou jamais prise) ; le portage (`hfp_ag_take_key@0x1400034a0`) reproduit la même fenêtre et la mise à jour `key_ms`. Test `scenario_m45_keys` : BVRA/CHUP/nudge, fenêtre 1500 ms.

### 3.3 `call` — `requested = enabled && slc`

- Original (`plus2_hfp_call@0x140001870`) : si `active`, vide `rx` puis `requested = enabled && slc` ; sinon `requested = false`.
- Portage (`hfp_ag_call@0x140003520`) : `req = enabled && slc; requested = req;`. Équivalent.

### 3.4 `tick` — demande SCO, reprise, garde 8 s, `sco_ms` 1500 ms, nudge

Décompilation du portage (`hfp_ag_tick@0x140003600`), superposable à l'original (`plus2_hfp_tick@0x1400018e0`) :

1. Si `requested && enabled && slc` :
   - `!pending` → `pending = true`, `since = now_us()`, `sco_ms = now_ms`, `ciev_report(CALL, 1)`, `audio_connect()`.
   - sinon, si `rate == 0 && !closing` : échange atomique `sco_lost` ; si `sco_retries < 3` → `sco_retries++`, `since = now_us()`, `audio_connect()`.
   - sinon, si `rate == 0 && !closing && now_us() - since > 8 000 000` → « no SCO audio; microphone muted for this call » puis `cancel()`.
   - nudge Muse si la fenêtre `sco_ms`/1500 ms est dépassée sans SCO (visible dans les deux binaires ; le port l'expose via `pf->nudge`).
2. Sinon : si `pending && !closing` → `closing = true` ; si `slc` : `ciev_report(CALL, 0)` + `audio_disconnect()` ; stats 3 lignes. Si `rate == 0` → remise à zéro `pending/closing/sco_retries/sco_lost`.

### 3.5 `audio_state` — 8 kHz CVSD / 16 kHz mSBC

- `HFP_AUDIO_DISCONNECTED` : si `rate != 0 && requested && slc && enabled` → `sco_lost = true` ; puis `rate = 0; capture = false`.
- `CONNECTED` / `CONNECTED_MSBC` : exige `requested && slc && enabled`, égalité des 6 octets de l'adresse avec `peer`, et `register_data_callback(incoming, outgoing) == 0` ; sinon `audio_disconnect()`. Sinon `rate = (state == MSBC) ? 16000 : 8000`.
- Original (`event@0x140001540`) : mêmes tests et même calcul.

### 3.6 Requêtes AT (nouveautés M4.5)

- `CIND` : original construit la tuple complète `(call, call_setup, ntk, signal, roaming, battery, held)` (ex. hors appel `0,0,1,0,0,4,0`) et l'envoie à `esp_hf_ag_cind_response(addr, requested, …)` (8 arguments dans ESP-IDF v6.0.3 : `remote_addr`, `requested`, `call`, `call_setup`, `call_held`, `signal`, `roaming`, `battery`). Le portage transporte les 7 indicateurs + `held` dans `hfp_platform_t.cind_response` ; test `at_requests` vérifie la tuple exacte et `call=1` en appel.
- `CLCC` : originale avec index actif puis secondaire (1 → 0) ; portage identique (séquence mock `mock_clcc_seq`).
- `UNAT` : original passe `NULL` (`(null)` dans le mock) ; portage identique (A5).
- `VRA` / `BVRA` / `CHUP` / `ATA` / `VOLUME_CONTROL` : routage et réponses conformes (scénarios `m45_keys`, `m45_route`, `at_requests`).
- `write` : gain `min(volume,100)/4`, `flush` si `volume <= 0` ou SCO absent ; compteurs TX quiet (`tx_nonzero`, `tx_above256`, `tx_peak`) et stats 3 lignes reproduits (scénario `m45_quiet` : deltas `160`, `150`, `2500`).
- `read` : attente bornée à 25 ms, silence si SCO tombé, jamais le micro local.

---

## 4. Constats issus de REA (à connaître avant utilisation)

### F-REA-1 — Le `flush` est consommé dans `outgoing()`, pas dans `write()` (comportement d'origine conservé)

`call(true)` met `flush = true`, `write()` pousse dans `tx`, et c'est le **premier `outgoing()`** qui échange `flush` à `false`, vide la file (`tx.r = tx.w`) et renvoie des zéros. Tout échantillon écrit entre `call(true)` et le premier `outgoing()` est perdu avec le flush. Le test `scenario_audio_path` le vérifie (premier outgoing = silence, donnée émise au second). Comportement conservé pour l'équivalence ; correctif suggéré (non activé) : consommer le flush dans `hfp_ag_write()` avant `hfp_q_push`.

### F-REA-2 — `read()` peut bloquer jusqu'à 25 ms

Boucle d'attente bornée vue en 3.6 : à appeler depuis la tâche voix, pas depuis une tâche temps réel critique. En cas de SCO tombé, `read()` renvoie du silence et jamais le micro local.

### F-REA-3 — La garde `peer` et la table d'opérations

L'original compare 6 octets (optimisé en `int`+`short`) ; le portage conserve `memcmp(addr, ag->peer, 6)`. Côté portage, chaque accès ESP-IDF est un appel indirect `(*ag->pf->xxx)(ag->pf->ctx, ...)`, ce qui rend le pilote testable sur hôte et a permis à REA de retrouver la machine d'état sans le SDK.

### F-REA-4 — API HFP AG et ESP-IDF 6.0.3 (angle mort A9, sources Internet)

Vérifié sur les sources officielles `espressif/esp-idf` :
- **v5.4.2** `components/bt/host/bluedroid/api/include/api/esp_hf_ag_api.h` déclare `esp_hf_ag_register_data_callback` et `esp_hf_ag_outgoing_data_ready`.
- **v5.5.2 / v6.0.0 / v6.0.2 / v6.0.3** ne les déclarent plus dans le header public ; l'API publique est Voice over HCI : `esp_hf_ag_register_audio_data_callback`, `esp_hf_ag_audio_buff_alloc/free`, `esp_hf_ag_audio_data_send`, avec `esp_hf_audio_buff_t {uint16_t buff_size; uint16_t data_len; uint8_t *data;}` et `audio_stat.sync_conn_handle` / `preferred_frame_size`.
- L'implémentation des anciennes fonctions reste dans `esp_hf_ag_api.c` sous `#if (BTM_SCO_HCI_INCLUDED == TRUE)` mais sans prototype public : avec `-Werror=implicit-function-declaration`, la source M4.5 d'origine ne compile pas contre le header 6.0.3 public. Le stub hôte `bluetooth/host_stubs/esp_hf_ag_api.h` masque ce fait.

Le portage `drivers/hfp/hfp_platform_esp.c` a deux branches compilées `-Wall -Wextra -Werror` :
- `ORBE_HFP_IDF_AUDIO_V2` (IDF ≥ 5.5, donc 6.0.3) : `esp_hf_ag_register_audio_data_callback`, `esp_hf_ag_audio_buff_alloc/free`, `esp_hf_ag_audio_data_send`, cadence `preferred_frame_size` ;
- branche historique (IDF ≤ 5.4 / stub hôte) : `esp_hf_ag_register_data_callback` / `esp_hf_ag_outgoing_data_ready`.

La branche V2 n'a pas été exécutée sur ESP-IDF réel ; la propriété du tampon après `audio_data_send` et la cadence exacte restent à valider sur carte. Le stub `tests/idf_v603_stub/` reprend exactement les signatures publiques 6.0.3 (sans les anciennes fonctions).

---

## 5. Limites de la preuve REA

- Les binaires analysés sont des harnais **x86-64 PE** compilés `-O1 -g` ; REA/Ghidra sur cette machine n'admet ni les chemins `H:\` ni les images flash ESP32 (`.bin`) sans table de partition reconnue. Aucune analyse Xtensa/ESP32-S3 n'a été faite.
- Les stubs de l'original remplacent les appels ESP-IDF par des compteurs (`host_sco_connects++`, etc.) : la décompilation prouve la logique de décision, pas le comportement radio réel.
- L'équivalence est vérifiée par **rejeu de tests** (`tests/test_hfp_state.c`, 10 scénarios, 0 échec sur le port ; 5 scénarios, 0 échec sur l'original M4.5) et par **comparaison de pseudo-code** (tableau §2), pas par exécution différentielle automatique des deux binaires.
- `drivers/hfp/hfp_platform_esp.c` compile contre les deux stubs d'API HFP (historique et 6.0.3, CTest `adapter_stub_old` / `adapter_idf_v603`), mais n'a pas été compilé avec le véritable SDK ESP-IDF ni exécuté sur carte.
