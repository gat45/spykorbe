# ORBE optimisé — portage C++/C + preuve REA des pilotes

**Date :** 16 décembre 2026
**Origine :** `H:\memllm\muse-spyke-orbe-claude` (dépôt non modifié — ce dossier est un portage autonome).
**Cible :** firmware ORBE / Muse Spyke Orbe pour M5StickC Plus2 (ESP32 classique, Xtensa LX6) et ESP32-S3 (Xtensa LX7).

---

## 1. Réponse courte

Un nouveau dossier `firmware/orbe-optimise/` a été créé et contient le portage du **moteur neuronal** (SNN + prédicteur + modèle de monde) et du **pilote HFP Audio Gateway** dans les langages les plus performants adaptés à l'ESP32 :

| Composant | Langage retenu | Pourquoi |
|---|---|---|
| Moteur impulsionnel, prédicteur, modèle de monde, budget | **C++20** (en-têtes inline, zéro allocation) | Même contrôle matériel que C, namespaces/RAII, et surtout **déballage unique des poids quantifiés** en table `float` (gain mesuré : 1,46× sur hôte, résultat bit à bit identique). |
| Pilote HFP Audio Gateway, file PCM | **C11** portable (table d'opérations `hfp_platform_t`) | Contrôle total, pas de dépendance ESP-IDF dans le cœur, testable sur hôte, **vérifié par REA** face au code d'origine. Adaptateur ESP-IDF séparé (`hfp_platform_esp.c`). |
| Couche applicative / worker | **C++20** (`app/orbe_app.*`) + adaptateur FreeRTOS (`app/orbe_idf_main.cpp`) | Logique testable hors carte, squelette de tâche 10 Hz. |
| Outils, tests, flash | **Python / CMake / Ninja** | Inchangé, scripts de test et de génération. |
| Assembly SIMD Xtensa | **Différé** (règle de gouvernance : uniquement là où la mesure montre un besoin) | Aucun profil sur carte n'a encore été fait. Candidat n°1 : le produit scalaire de `current()` via `dsps_dotprod_f32_aes3` d'ESP-DSP (`modules/dotprod/float/dsps_dotprod_f32_aes3.S`), une fois le besoin mesuré sur ESP32-S3. |
| Rust / Zig | **Non retenus** pour cette passe | Rust a une bonne maturité ESP-IDF mais impose une FFI pour réutiliser les pilotes C/ESP-IDF et ne montre pas de gain de performance ici ; Zig reste expérimental sur Xtensa. Ils restent ajoutables pour le moteur sans toucher aux pilotes. |

> **Précision cible :** le M5StickC Plus2 (ESP32-PICO-V3-02) est un **ESP32 classique Xtensa LX6** (pas d'unités vectorielles LX7 de l'ESP32-S3) ; les optimisations SIMD Xtensa concernent donc l'ESP32-S3 (Waveshare 2,06" / DevKitC), pas la M5. Le tableau « Heltec V4 » de l'étude amont ne correspond à aucune carte de ce dépôt ; il n'a pas été utilisé comme cible.

---

## 2. Arborescence

```
firmware/orbe-optimise/
├── CMakeLists.txt                 # build hôte (gcc/g++ + Ninja, tests CTest)
├── README.md                      # ce rapport
├── ANGLES-MORTS.md                # audit critique : failles trouvées, preuves, corrections/limites
├── engine/
│   ├── orbe_model.h               # copie inchangée de esp32s3/avatar/model.h (poids, graphe)
│   ├── orbe_world.hpp             # portage C++ de orb_world.h (C++20 inline)
│   ├── orbe_engine.hpp            # portage C++ de cortex.h + orb_budget.h (banques float)
│   ├── orbe_forecast.hpp          # portage C++ de forecast.h
│   └── orbe_engine.cpp
├── app/
│   ├── orbe_app.hpp / .cpp        # worker applicatif sans FreeRTOS (tick 10 Hz, gap, monde)
│   └── orbe_idf_main.cpp          # adaptateur ESP-IDF/FreeRTOS (non compilé ici, #if ESP_PLATFORM)
├── drivers/hfp/
│   ├── hfp_ag.h / hfp_ag.c        # pilote HFP AG C11 portable (portage de la version générée M4.5)
│   ├── hfp_pcm.h                  # file PCM (portage de hf_pcm.h)
│   └── hfp_platform_esp.c         # adaptateur ESP-IDF double API (≤5.4 et Voice over HCI ≥5.5) + symboles plus2_hfp_*
├── tests/
│   ├── mock_hfp_platform.h/.c     # mock hôte HFP (M4.5 : route, clés, quiet, CIND/CLCC complets)
│   ├── test_hfp_state.c           # 10 scénarios HFP (5 d'origine + audio + AT + route + clés + quiet)
│   ├── orig_core.c                # enveloppe C du moteur d'origine (comparaison)
│   ├── orig_world_core.c          # enveloppe C du monde d'origine
│   ├── orig_forecast_core.c       # enveloppe C du prédicteur d'origine (comparaison)
│   ├── test_engine_equiv.cpp      # équivalence bit à bit, 4096 pas + gap NaN + fuzz 2000 pas
│   ├── test_world_equiv.cpp       # équivalence du modèle de monde + fuzz 20000 échantillons
│   ├── test_forecast_equiv.cpp    # équivalence bit à bit du prédicteur, 4096 pas
│   ├── test_budget.cpp            # portage de test_budget.c
│   ├── test_app.cpp               # test hôte de la couche applicative (aligné orb_worker.h)
│   ├── bench_engine.cpp           # banc original C vs portage C++
│   ├── probe_m45_original.c       # harnais de sonde REA pour la source M4.5 générée
│   └── idf_v603_stub/             # signatures publiques exactes ESP-IDF 6.0.3 (sans l'ancienne API HFP)
└── rea/
    ├── REA-DRIVERS.md             # preuve REA détaillée (adresses, extraits, constats)
    ├── probes/hfp_original_m45.exe # harnais hôte compilé depuis la source M4.5 générée
    ├── probes/hfp_port_m45.exe     # harnais hôte compilé depuis le portage C11 M4.5
    ├── probes/hfp_original.exe, hfp_port.exe  # sondes v1 (base pré-patchs, historique)
    └── evidence/
        ├── hfp-original-m45.rea.json # bundle REA courant (45 enregistrements)
        ├── hfp-port-m45.rea.json     # bundle REA courant (62 enregistrements)
        ├── hfp-original.rea.json     # bundle v1 (19 enregistrements, historique)
        └── hfp-port.rea.json         # bundle v1 (32 enregistrements, historique)
```

Aucun fichier du dépôt d'origine n'a été modifié. Les seules dépendances du portage vers l'original sont **lecture seule** dans les harnais de comparaison (`tests/orig_core.c`, `tests/orig_world_core.c`) et la copie de `model.h`.

---

## 3. Optimisation : ce qui change réellement

### 3.1 Poids quantifiés pré-déballés (gain principal)

Dans l'original (`cortex.h:40-54`), chaque appel à `orb_current()` relit les poids compactés en flash via `orb_weight()` : extraction de 2/4/8/16 bits avec décalages et masques, **à chaque cellule et à chaque pas** (5 ticks × jusqu'à 200 cellules). Le portage (`engine/orbe_engine.hpp`) :

- calcule une seule fois au démarrage les mêmes valeurs `float` dans `weights_[4][1800]` (4 banques × 1 800 poids = 7 200 floats = **28,8 Ko**) ;
- `current()` fait ensuite de simples multiplications/additions `float` dans le **même ordre** que l'original ;
- `unpack_weight()` reprend mot pour mot l'expression de `orb_weight()` → résultats **bit à bit identiques** (vérifié, §4).

Compromis à arbitrer sur carte : 28,8 Ko de RAM en plus (table en RAM interne ou PSRAM selon le profil ; sur ESP32-S3 avec PSRAM octale, la placer en PSRAM ou la garder interne selon le budget) contre la suppression des opérations bit à bit sur le chemin chaud. Le banc hôte ne préjuge pas du coût relatif flash/RAM sur Xtensa.

### 3.2 Mesure hôte (x86-64, MinGW LLVM, `-O3 -ffp-contract=off`)

`bench_engine.exe` (4 096 pas × 6 répétitions, meilleur temps) :

| Version | Temps par pas (dernière exécution) |
|---|---|
| Original C (poids déballés à chaque pas) | **19 112,7 ns/pas** |
| Portage C++ (banques `float` pré-déballées) | **13 100,8 ns/pas** |
| Rapport | **1,46×** (31,5 % de temps en moins) |

État final identique (`phase=0 large=1 loss=3.45830798`). Le ratio varie d'environ ±3 % d'une exécution à l'autre (relevés précédents : 1,46× à 1,50×). **Ce sont des chiffres hôte**, pas une mesure ESP32/ESP32-S3 : à refaire sur carte avant toute décision SIMD.

---

## 4. Tests exécutés (hôte, 16/12/2026)

Configuration : `cmake -S . -B build -G Ninja -DCMAKE_C_COMPILER=gcc -DCMAKE_CXX_COMPILER=g++` puis `cmake --build build` et `ctest --test-dir build`.

**`ctest` : 9/9 tests passés** (2,4 s au total).

| Test | Résultat |
|---|---|
| `hfp_state` | 10/10 scénarios PASS, 0 échec : 5 scénarios d'origine + audio + AT (tuple CIND complète, CLCC index 1→0, UNAT `NULL`) + `m45_route` + `m45_keys` (BVRA/nudge/fenêtre 1500 ms/CHUP/VR off) + `m45_quiet` (`tx_nonzero`/`tx_above256`/`tx_peak` et 3 lignes de stats). |
| `engine_equiv` | **0 écart bit à bit** sur 4 096 pas (dont gap à t=2048) + fuzz différentiel 2 000 pas aléatoires : 0 écart ; gap NaN identique. |
| `world_equiv` | **0 écart** sur la trace synthétique complète + fuzz différentiel 20 000 échantillons (phases et pas aléatoires) : état `OrbWorld` identique octet par octet. |
| `forecast_equiv` | **0 écart bit à bit** sur 4 096 pas pseudo-aléatoires (+ pas extrêmes) : `Forecast` de `forecast.h` vs `orbe_forecast.hpp`, 4 095 échantillons appris. |
| `budget` | 256 transitions, mises à jour 104 000 → 64 000 par 128 pas, sélection/restauration conformes. |
| `app` | Worker hôte aligné sur `orb_worker.h` : mode Off, gap > 500 ms, Speaking, mapping `forecast.prev` = `{us, RAM, PSRAM}` borné, `WM_SCAN` prioritaire sur `WM_TRANSFER`, remises à zéro à 128 échantillons. |
| `bench_engine` | Équivalence des taux avant/après chronométrage + mesure §3.2. |
| `adapter_stub_old` | `hfp_platform_esp.c` compile `-std=c11 -Wall -Wextra -Werror -DESP_PLATFORM` contre `bluetooth/host_stubs` (API historique, IDF ≤ 5.4). |
| `adapter_idf_v603` | Même compilation contre `tests/idf_v603_stub` (signatures publiques exactes ESP-IDF 6.0.3, API Voice over HCI). |

Reproduction :

```powershell
# depuis firmware/orbe-optimise
cmake -S . -B build -G Ninja -DCMAKE_C_COMPILER=gcc -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release
cmake --build build
ctest --test-dir build --output-on-failure
```

---

## 5. REA pour les pilotes

REA (Ghidra 12.2, cibles PE x86-64) a été utilisé sur deux harnais hôte compilés `-O1 -g` à partir de la **source M4.5 générée** (`bluetooth/generated-M4.5-muse-spyke-orbe-claude/plus2_hfp.c`, 11 230 o) et du portage C11 :

| Rôle | Sonde | SHA-256 | Bundle REA |
|---|---|---|---|
| Original M4.5 | `rea/probes/hfp_original_m45.exe` | `5f3da7ff…da210bc` | `rea/evidence/hfp-original-m45.rea.json` (45 enregistrements) |
| Portage C11 M4.5 | `rea/probes/hfp_port_m45.exe` | `a4fa51e7…892f142` | `rea/evidence/hfp-port-m45.rea.json` (62 enregistrements) |

Les bundles v1 (`hfp-original.rea.json`, `hfp-port.rea.json`) portaient sur la base pré-patchs et sont conservés comme historique. Les deux sondes M4.5 s'exécutent sans échec (`0 failure(s)`). Nouveautés M4.5 confirmées par REA : `plus2_route_set/get`, `plus2_take_key` (fenêtre 1500 ms), `sco_ms`/nudge, tuple CIND 7 champs + `held`, CLCC index 1→0, UNAT `NULL`, compteurs TX quiet et stats 3 lignes.

Ce que REA a permis de prouver (détails et extraits dans `rea/REA-DRIVERS.md`) :

- procédures retrouvées et comparées une à une : `plus2_hfp_select/cancel/call/busy/tick/read/write` ↔ `hfp_ag_select/cancel/call/busy/tick/read/write`, `event` ↔ `hfp_ag_slc_state` / `hfp_ag_audio_state` / `hfp_ag_*_request` ;
- mêmes gardes : `select` seulement si `!enabled && !slc` ; `requested = enabled && slc` ; SCO demandé au premier `tick` puis reprise si `sco_lost` avec `sco_retries < 3` et garde `> 8 000 000 µs` ; fermeture SCO/CIEV `call=0` quand l'appel s'arrête ;
- même choix de débit : `HFP_AUDIO_CONNECTED` → 8 000 Hz (CVSD), `CONNECTED_MSBC` → 16 000 Hz (mSBC) ; callback audio refusé si pair différent, hors appel ou si l'enregistrement échoue ;
- `write` : gain `min(volume,100)/4`, `flush` si `volume <= 0` ou SCO absent ; `read` : attente bornée à 25 ms, silence si SCO tombé, jamais le micro local.

Constats REA notables :

1. **F-REA-1 — flush paresseux (comportement d'origine conservé)** : `call(true)` pose `flush=true`, et c'est le **premier `outgoing()`** qui vide la file `tx` (`r = w`) et renvoie des zéros. Tout échantillon poussé par `write()` entre `call(true)` et ce premier callback est donc perdu avec le flush. Le portage reproduit ce comportement (test `scenario_audio_path`) ; piste de correction documentée dans `rea/REA-DRIVERS.md` §4.
2. **F-REA-2** : `read()` peut attendre jusqu'à 25 ms (boucle de polling) — à garder dans la tâche voix.
3. **Limites** : REA n'admet pas les chemins `H:\` (copies analysées dans `E:\temp\opencode\orbe_rea\`) ni les images flash `.bin` ESP32 (pas de table de partitions vérifiable) ; la preuve porte sur le code compilé du pilote, pas sur un binaire Xtensa.

---

## 6. Après le portage : intégration ESP-IDF (non compilée ici)

Le dossier contient tout pour compiler sur hôte, mais **aucune compilation ESP-IDF/Xtensa ni aucun flash n'a été faits** ici (pas de toolchain dans l'environnement). Pour intégrer :

1. **Moteur** : ajouter `engine/` tel quel dans le composant C++ du firmware (`orbe_engine.hpp`, `orbe_world.hpp`, `orbe_forecast.hpp`). `Orbe`/`Engine` peuvent être placés en PSRAM ; `weights_` (28,8 Ko) est dans `Engine`.
2. **Pilote HFP** : remplacer `bluetooth/plus2_hfp.c` + `hf_pcm.h` par `drivers/hfp/hfp_ag.c` + `hfp_pcm.h` + `hfp_platform_esp.c` (mêmes symboles `plus2_hfp_*`, `plus2_take_key`, `plus2_route_set/get` que la sortie M4.5). **Attention (A2) :** les patchs Python `plus2_mic.py`, `plus2_quiet.py`, `plus2_keys.py`, `plus2_route.py`, `plus2_exclusive.py` éditent `plus2_hfp.c` par ancres exactes et `check_patch_chain.py` rejoue la chaîne : ils ne s'appliquent **pas** si `hfp_ag.c` remplace ce fichier. Le comportement M4.5 est déjà porté dans `hfp_ag.c` (route, clés, quiet, VR, CLCC, CIND, UNAT, stats) ; l'injection automatique dans `prepare.sh` reste à faire lors de l'intégration réelle. Compiler en C11 avec `-std=gnu11`.
   **API ESP-IDF (A9) :** le header public ESP-IDF 6.0.3 ne déclare plus `esp_hf_ag_register_data_callback` / `esp_hf_ag_outgoing_data_ready` (retirées depuis v5.5 au profit de Voice over HCI). `hfp_platform_esp.c` sélectionne automatiquement la branche V2 (`ORBE_HFP_IDF_AUDIO_V2`) ou l'ancienne ; la source M4.5 d'origine, elle, ne compile pas contre le header 6.0.3 public sans prototypes ajoutés (le stub hôte `host_stubs/esp_hf_ag_api.h` masque ce fait).
3. **Worker** : brancher `app/orbe_idf_main.cpp` sur les fonctions Muse (`muse_state_*`, `muse_voice_*`) et LVGL ; le fichier n'est compilé que sous `ESP_PLATFORM`.
4. **Mesurer sur carte** : comparer les timings `spykorbe peak_us` avec l'original (M5 et S3), vérifier la consommation RAM/PSRAM, puis seulement décider d'un noyau Xtensa/ESP-DSP pour `current()`.
5. **Piste son BT (rapport précédent)** : `CONFIG_BT_HFP_WBS_ENABLE=n` (CVSD 8 kHz) si le mSBC over HCI perd des paquets avec le Wi-Fi ; le portage gère déjà 8 000/16 000 Hz.

---

## 7. Limites

- Aucun build ESP-IDF 6.0.3, aucun flash, aucun test matériel dans cette passe ; `app/orbe_idf_main.cpp` reste un squelette non compilé ici. `drivers/hfp/hfp_platform_esp.c` compile contre les deux stubs d'API HFP (historique et 6.0.3), mais la branche Voice over HCI n'a pas été exécutée sur ESP-IDF réel (propriété du tampon après `audio_data_send`, cadence d'un paquet par paquet entrant à valider sur carte).
- Audit critique et angles morts détaillés dans `ANGLES-MORTS.md` (A1–A10).
- Le chemin expérimental `ORB_RLS38=1` (`rls.h`, covariance 38 dimensions) n'a pas été porté ; seul le chemin par défaut `ORB_D=16` (LMS normalisé, testé par `check.c`) l'est.
- `orbe_app.hpp` adapte `forecast.step` (appelé au rendu dans `muse_pixel.c` de l'original) et le calcul de `WM_COMPUTE` ; le comportement du worker temps réel (files, priorités, NVS) reste à recâbler dans le SDK Muse.
- Le gain 1,46× est mesuré sur hôte x86-64 (LLVM-MinGW) et n'est pas une mesure ESP32 ; le surcoût mémoire de 28,8 Ko est à arbitrer selon la carte.
- La preuve REA porte sur des binaires hôte x86-64, pas sur le binaire Xtensa flashé ; les bundles JSON conservent les preuves exportées de la session.

---

## 8. Projet `lang-fr/` (modèle de langue PC → C)

Le sous-dossier `lang-fr/` contient maintenant aussi un **Transformer causal avec
cache KV** (327 840 paramètres, 4,872 bits/token → **1,740 bits/octet Q8** sur le
test ; export C vérifié `TRANSFORMER C ok : 26/26 tokens`, écart 2,86e-6). Le plan
d'intégration dans Orbe est dans `INTEGRATION_PLAN.md` (fusion world model ↔ LLM).

Le sous-dossier **`lang-fr/`** comble les manques du banc français d'origine : BPE relié à un GRU entraîné (42 640 paramètres, **2,291 bits/octet Q8** sur le test), MLP par octet sérialisable et corrigé (quantification Q4/Q2 depuis FP32), routeur d'intentions (21/24), mémoire temporelle LIF/tanh (1 446 paramètres) et **export C Q8 vérifié** (MLP : 32/32 argmax ; GRU : 16/16 tokens, écarts logits < 4e-6). Tests : `python -m pytest` → **24 passed** ; banc complet : `python run_bench.py` (~41 s) → `lang-fr/artifacts/bench_report.json`. Détails, réponses aux 30 questions et limites dans `lang-fr/README.md`.
