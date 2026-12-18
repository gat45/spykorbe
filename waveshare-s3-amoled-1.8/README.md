# Waveshare ESP32-S3-Touch-AMOLED-1.8 : Muse + SpykOrbe (18/12/2026)

Ce rapport couvre la sauvegarde complète de la carte, l'analyse REA du firmware d'origine, la compilation et le flash de Muse + SpykOrbe, le premier démarrage, le bilan des convergences avec la M5StickC Plus2 et les essais du modèle de langage ORBE pour 8 Mo de PSRAM.

## Bilan du 18/12/2026

| Point | Statut | Preuve |
|---|---|---|
| Sauvegarde des 16 Mo d'origine | Faite et vérifiée sur la puce (`verify-flash`, MD5 calculé par la carte) | §2, `sauvegarde-origine/SHA256SUMS` |
| Copies de la sauvegarde | H: (`backups/`) et D: (`memllm-sauvegardes`), privées | `sauvegarde-origine/OU-EST-LA-SAUVEGARDE.md` |
| Analyse REA du firmware d'origine | Démo Waveshare « brook » (esp-brookesia + XiaoZhi, IDF 5.5.5), 10 sommes de contrôle sur 10 valides | §3 |
| Secrets dans la NVS d'origine | Aucun : une seule entrée, `nvs.net80211.ap.sndchan` | §2 |
| Flash Muse + SpykOrbe | Fait, chaque écriture vérifiée | §4 |
| Démarrage | PSRAM 8 Mo, carte reconnue, écran initialisé, aucun plantage | `resultats/boot-muse-spykorbe.log` |
| SpykOrbe sur la carte | Actif : 100 neurones, un pas en 5 ms au pire | `spykorbe: n=100 peak_us≈5000` |
| RAM interne | **33 Ko libres après le scan Wi-Fi** ; 5,9 Mo de PSRAM | §4 |
| Casque Bluetooth | Pas de Bluetooth classique sur la S3 : le casque passe par l'iPhone, le son local par l'ES8311 | §5 |
| ORBE pour la S3 | 2,879 → 2,463 (900 récits) → **1,792 b/o** (117 k paramètres, 78 Ko). Une seule graine, même test, mesuré sur PC | §6 |
| Non testé sur la carte | Appairage Muse avec l'iPhone, son par l'ES8311, voix de l'Orbe, modèle V2-S3 | Limites |

**Décision de publication.** Toute la demande a été poussée (scripts, résultats, rapport, binaires Muse + SpykOrbe), **sauf l'image du firmware d'origine**. CLAUDE.md interdit d'importer dans ce dépôt public des données étrangères au projet, et ce binaire du fabricant Waveshare en est une. L'image reste privée ; ce dépôt n'en garde que l'empreinte et l'emplacement local.

**Suites proposées :**
1. Tester sur la carte l'appairage Muse avec l'iPhone, le son par l'ES8311 et la voix de l'Orbe.
2. Mesurer la RAM interne sous charge (BLE connecté et voix).
3. Porter le modèle V2-S3 sur la carte, avec un runtime qui déquantifie les poids et utilise ESP-DSP, puis mesurer le temps par token.
4. Ajouter plus de données d'entraînement. Le corpus TinyStories-FR ne sera téléchargé qu'avec accord.

## 1. La carte

- **Puce :** ESP32-S3 (QFN56) rev 0.2, 16 Mo de flash, 8 Mo de PSRAM octale (fabricant AP, 3 V). Mesuré avec `esptool flash-id`.
- **Périphériques :**
  - écran AMOLED piloté par un CO5300 ;
  - codec audio ES8311, avec **haut-parleur et micro intégrés** ;
  - lecteur de carte SD (SDMMC 1 bit) ;
  - gestion de l'alimentation par un AXP2101.
- **Radio :** BLE seulement. Pas de Bluetooth classique, donc **pas d'A2DP/HFP** vers un casque.

## 2. Sauvegarde du firmware d'origine (`sauvegarde-origine/`)

- **Fichier :** image de la flash complète de 0x0 à 0x1000000, **non publiée** (données du fabricant, voir CLAUDE.md). Son sha256 est dans `SHA256SUMS` (`06702a4d…`) et son emplacement local dans `OU-EST-LA-SAUVEGARDE.md`.
- **Vérifiée sur la puce :** `esptool verify-flash 0x0`, la puce calcule l'empreinte MD5 de chaque zone et esptool la compare au fichier. Résultat : conforme.
- **Lecture :** les lectures USB de 64 Ko et plus échouaient à 6 endroits. `scripts/fast_read.py` lit tout dans une seule session esptool, par blocs de 64 Ko, et repasse à 1 Ko en cas d'échec.
- **Contenu privé :** la zone de réglages (`nvs`) ne contient qu'une entrée, `nvs.net80211.ap.sndchan`. Aucun mot de passe Wi-Fi, jeton ni clé n'a été trouvé (`scripts/nvs_keys.py` affiche les clés, jamais les valeurs).
- **Retour à l'origine :**
  `py -m esptool --chip esp32s3 --port COM6 write-flash 0x0 waveshare-amoled18-origine-16MB.bin`
  (ou `Restore-S318` dans `scripts/s318-tools.ps1`).

## 3. Analyse REA du firmware d'origine

REA, au format `esp-flash-image`, lit la table de partitions à 0x8000 et décode les images ESP. Les sommes de contrôle et les sha256 ajoutés à la fin des images sont tous valides : 10 sur 10 vérifiés, aucune contradiction.

| Élément | Valeur |
|---|---|
| Bootloader | ESP-IDF v5.5.5, esp32s3, 3 segments |
| Table de partitions | 7 entrées, MD5 valide |
| Application | `factory` à 0x200000 (8 Mo), aucune partition OTA |
| Projet | `esp32-s3-touch-amoled-1-8-brook` v1.0.1-10-g2e8abde-dirty, IDF v5.5.5 |
| ELF sha256 | `74f29fb2…` |
| Autres partitions | `nvsfactory` (200 Ko, vide), `nvs` (840 Ko), `model` (960 Ko, modèle de mot d'éveil), `storage` (6 Mo) |

Les chaînes de caractères de l'application montrent ce que fait le firmware d'origine :
- un lanceur « téléphone » **esp-brookesia** (barre de navigation, applications, dont un jeu Gravitysphere) ;
- **LVGL 9** pour l'affichage ;
- l'assistant vocal **XiaoZhi** (`https://api.tenclass.net/xiaozhi/ota/`, polices xiaozhi) ;
- des enregistrements, sessions « AIChats », photos et vidéos sur la carte SD (`/sdcard/Waveshare/...`).

Ce sont des déductions faites à partir des chaînes, pas une exécution du firmware.

## 4. Muse + SpykOrbe (`firmware-muse-spykorbe/`)

- **Version :** SDK Muse 5e011153 avec l'avatar SpykOrbe (`firmware/esp32s3/integrate.py` du dépôt muse-spyke-orbe), profil `board.sh build s3-18` (`muse-gadget-waveshare-s3-18`).
- **Compilation :** ESP-IDF 6.0.3. Le test hôte passe (`ORB_GRAPHICS_PASS`), `orb_worker` est présent dans le firmware, et la configuration ne contient ni jeton ni Wi-Fi.
- **Adaptations par rapport au build brut :**
  - `ota_data_initial.bin` (8 Ko vides) est ajouté : il manquait dans la copie ;
  - `nvs-vierge-48K.bin` est écrit à 0x11000. La nouvelle zone de réglages tombe dans l'ancienne `nvsfactory`, qu'il fallait effacer pour que Muse démarre sur une zone propre.
- **Flash :** bootloader à 0x0, table de partitions à 0x10000, NVS vierge à 0x11000, otadata à 0x1d000, application à 0x20000. Chaque écriture a été vérifiée par esptool (« Hash of data verified »).
- **Premier démarrage** (`resultats/boot-muse-spykorbe.log`, identifiants masqués) :
  - PSRAM de 8 Mo détectée à 80 MHz ;
  - carte reconnue (« Waveshare ESP32-S3-Touch-AMOLED-1.8 ») ; AXP2101 prêt ; écran CO5300 créé ;
  - **SpykOrbe actif** : `spykorbe: n=100 peak_us≈5000`, soit un pas du réseau de 100 neurones en 5 ms au pire ;
  - aucun plantage, aucun redémarrage du watchdog. Une erreur bénigne apparaît : `gpio_install_isr_service already installed`.
- **Mémoire au démarrage :**
  - avant le Wi-Fi : 213 Ko de RAM interne libres, 5,9 Mo de PSRAM ;
  - **après le scan Wi-Fi : 33 Ko de RAM interne libres**, avec 4,5 Mo de PSRAM libres.

## 5. Point et convergences : M5StickC Plus2 contre S3 AMOLED 1.8

| Axe | Plus2 (ESP32, 2 Mo PSRAM) | S3 AMOLED 1.8 (8 Mo PSRAM) | Convergence |
|---|---|---|---|
| RAM | La RAM interne est le goulot (A2DP + BLE + Wi-Fi) | 5,9 Mo de PSRAM, mais **seulement 33 Ko internes après le Wi-Fi** | Le goulot reste la RAM interne, pas la PSRAM : on ne met dans la RAM interne que ce qui l'exige (DMA, piles des tâches) |
| Son | A2DP vers les Shokz (s24-s26) | ES8311 + haut-parleur local, pas d'A2DP | Même chemin d'appel (`headset_write`) ; sur la S3, la sortie est l'ES8311, et le casque passe par l'iPhone |
| Casque | Direct depuis la M5 | Impossible depuis la carte | **iPhone au centre** : les Shokz se connectent au téléphone (multipoint) |
| SpykOrbe | Réseau de 100 neurones, forecast v2 | Réseau de 100 neurones, 5 ms au pire | Même code (`integrate.py`). La S3 a de la place pour 1 000 neurones et plus, à mesurer |
| ORBE (texte) | V2, 26 000 paramètres, 11,4 ms/token | Peut tenir un modèle de 0,1 à 2 M paramètres | Même runtime et même voix ; seul le modèle change selon la RAM |
| Voix de l'Orbe | Synthé formantique vers A2DP | Synthé formantique vers l'ES8311 | `orbe_voice.h` se réutilise tel quel |
| LLM local | Rien sur la carte | Le firmware d'origine utilise XiaoZhi, qui a un serveur auto-hébergeable | Le mode local peut passer par un serveur sur l'iPhone ou le PC (voir le rapport des forks dans muse-spyke-orbe) |

## 6. Modèle ORBE pour la S3 (`orbe-llm-s3/`)

Les entraînements sont faits sur PC avec `orbe_v2_verified.py`. Chaque modèle n'a été entraîné qu'une fois, avec la graine 0. Le jeu de test est le même que celui de V2 : 20 récits, déjà utilisés pour choisir V2, donc le résultat est indicatif.

| Modèle | Paramètres | Q4 | Bits par octet | Top-1 | Commentaire |
|---|---|---|---|---|---|
| V2 actuel (Plus2) | 26 240 | 18 Ko | 2,879 | 38,3 % | 100 récits d'entraînement |
| V2, 900 récits | 26 240 | 18 Ko | **2,463** | 46,0 % | −14 %, uniquement grâce aux données |
| V2-S3 (d64, 3 couches, 4 têtes, T32, BPE512, 900 récits) | 117 376 | 78 Ko | **1,792** | 34,1 % par token | −38 % par octet. Le top-1 n'est pas comparable, car un token couvre plus d'octets |

Les bits par octet et le top-1 viennent des `.json` de chaque modèle.

**Pistes, axe par axe :**
- **Qualité :** il faut d'abord plus de données. Un corpus TinyStories-FR plus grand reste à télécharger, et ne le sera qu'avec accord.
- **Tokeniseur :** BPE 512 à 1024. La table de fusions `talk_merge` est à régénérer.
- **Vitesse :**
  - le runtime actuel décode les poids 4 bits un par un ;
  - déquantifier vers float32 ou int8 au démarrage et utiliser ESP-DSP/PIE est estimé 10 à 30 fois plus rapide ;
  - le pic de 44 ms vient de la remise à zéro de la fenêtre de contexte.
- **Mémoire :** poids en PSRAM octale ; la RAM interne reste pour le DMA.
- **SpykOrbe :** le canal `rates` n'a jamais été entraîné. On garde donc le pilotage actuel (début de phrase et température).

## 7. Scripts (`scripts/`)

| Script | Rôle |
|---|---|
| `build-s318.sh` | Compile Muse + SpykOrbe pour la s3-18 dans WSL (ESP-IDF 6.0.3, SDK local) |
| `collect-s318.sh` | Copie les fichiers à flasher et vérifie le build |
| `s318-tools.ps1` | Vérifie le port, assemble et vérifie la sauvegarde, flashe et restaure |
| `fast_read.py` | Lecture robuste de la flash dans une seule session esptool |
| `fill_s3.ps1` | Ancienne version de cette lecture robuste |
| `probe_s3.py` | Table de partitions, identité de l'application, indices sur la carte |
| `nvs_keys.py` | Clés NVS, sans les valeurs |
| `mon_s3.py` | Journal série, avec masquage des adresses MAC, des jetons et des IP |

## Limites

- **Ce qui n'a pas été testé :** l'appairage Muse avec l'iPhone, le son par l'ES8311, la voix de l'Orbe et le modèle V2-S3 sur la carte.
- **Ce qui n'a pas été mesuré :** les 33 Ko de RAM interne libres après le Wi-Fi n'ont pas encore été mesurés sous charge (voix, BLE connecté).
- **Les droits sur le firmware Waveshare** d'origine présent dans la sauvegarde n'ont pas été vérifiés.
