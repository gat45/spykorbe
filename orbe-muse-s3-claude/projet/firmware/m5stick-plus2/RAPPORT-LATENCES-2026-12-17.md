# Latences et bugs M6 : mesures, causes, corrections (17/12/2026)

Carte M5StickC Plus2 + casque Shokz OpenRun Pro 2.

- **Image flashée le 17/12 :** `images-claude/Muse-Plus2-M5-toutenun-M6-s19.bin`, sha256 `31f6051a4d3274bf643b4961b52da0e884c12fbf5e3a8d587eaf85091ea630eb`. Elle comprend les sections 1 à 19 de `plus2_m6.py`. Le test de reconnexion passe, la compilation ne donne aucun avertissement, et le démarrage a été vérifié.
- **Retour arrière :** `images-claude/Muse-Plus2-M5-toutenun-M6.bin`, sha256 `a23d2735…`, à écrire en 0x20000.
- **Mise à jour du 17/12 après-midi :** l'image `-s20` (sections 1 à 20) a remplacé `-s19` sur la carte. Voir `RAPPORT-TAMPON-2026-12-17.md`.

Sources des mesures : journaux série `m6ptt`, `m6a2dp`, `m6nb`, `m6pace2`, `m6call2` et `pair2`, enregistrés du 16 au 17/12. Pour les appels, il n'y a qu'un exemple de chaque côté : ce sont des indices forts, pas encore des statistiques.

## 1. Ce qui a été mesuré

| Étape | Mesure | Cause |
|---|---|---|
| Appui → demande du canal audio (SCO) | 254 à 266 ms, sur 6 notes | Seuil `HOLD_MS` de 250 ms du SDK, qui distingue un appui court d'un appui long |
| Demande → canal ouvert | 34 et 96 ms quand le lien est actif ; 875 à 967 ms après 7 s d'inactivité ; 1 965 ms avec la section 14 | Veille « sniff » de Bluedroid ; suspension A2DP de la section 14 |
| Début de note perdu, enregistré en silence | 0,5 à 1,2 s | Tant que le canal audio n'est pas ouvert, le micro casque renvoie des zéros |
| Note entièrement vide | `m6a2dp` n°1 (2,06 s à −100 dBFS) ; `m6nb` n°1 | Canal ouvert après le relâchement ; casque pas encore relié |
| Relâchement → note envoyée | 0,12 et 0,31 s avec le canal fermé ; **6,56 s** avec le canal ouvert (`m6ptt`, 93 Ko) | Wi-Fi et Bluetooth se partagent la même radio |
| Accusé de réception → réponse texte | 4,1 s ; 5,5 s ; 11,2 s | Serveur Muse, hors de notre contrôle |
| Appel : réponse du serveur, puis appel établi | Sans casque (`pair2`) : 0,38 s puis 1,45 s, 73 trames audio jouées en 19 s. Avec le canal audio ouvert (`m6call2`) : **12,6 s puis 12,7 s**, 10 trames en 25 s | Radio partagée |
| Raccrocher → fin d'appel confirmée | **15 s** : la fin d'appel reste sans réponse pendant 10 s, puis la connexion est coupée. Une fois le canal fermé, la confirmation arrive en 0,35 s | Radio partagée, et canal audio rouvert pendant le raccrochage (§2.5) |

## 2. Causes

### 2.1 La réponse d'une note est du texte seul

- **Le SDK :** dans `muse_chat_session.cpp`, `start_tts` remplace la parole par du silence pour cadencer les sous-titres. Le README le note aussi (l. 99).
- **Ce qu'on entend sur une note :** seulement le bip de relâche, dont la crête fixe 6643 apparaît dans les journaux.
- **Mes sections 14 et 16 :** elles transmettaient donc du silence en A2DP. En plus, elles coupaient le lien mains-libres après chaque note, ce qui obligeait l'appui suivant à le reconnecter.
- **La voix n'existe que dans l'appel en direct** (`/voice/realtime`).

### 2.2 Wi-Fi et Bluetooth sur une seule radio

- **La documentation ESP-IDF 6.0.3** (`api-guides/coexist.rst`) classe « Wi-Fi STA connecté + BR/EDR connecté » en **Y (supporté)**. *Corrigé le 17/12 : j'avais d'abord écrit C1 (« instable ») ; C1 concerne le mode point d'accès (SoftAP) et le mode renifleur, pas notre cas.* La même page recommande de placer la tâche Wi-Fi sur un autre cœur que le contrôleur et la pile Bluetooth ; sur la M6, tout est sur le cœur 0. Voir `RAPPORT-TAMPON-2026-12-17.md`.
- **Le canal audio (SCO/eSCO) réserve des créneaux radio fixes.** Pendant qu'il est ouvert, le débit Wi-Fi s'effondre : environ 14 Ko/s pour l'envoi d'une note.
- **Pas de réglage disponible :** l'ancienne fonction de priorité Wi-Fi/Bluetooth (`esp_coex_preference_set`) est dépréciée. Aucun réglage spécifique au canal audio n'existe dans le Kconfig du contrôleur.

### 2.3 Micro du casque seulement

- **La version M6 inclut `plus2_exclusive.py`,** qui libère le micro interne et le haut-parleur (I2S) et met le buzzer à 0. Sans casque relié, un appel n'a donc ni micro ni son.
- **Pas de repli possible :** `plus2_hfp_read` renvoie des zéros tant que le canal audio n'est pas ouvert (« never mix sources »). Il n'existe pas de micro interne sur lequel se rabattre.

### 2.4 La veille « sniff » de Bluedroid

- **Le fichier `bta/dm/bta_dm_cfg.c`** (profil AG) met le lien en sniff après 7 000 ms : à l'ouverture de la connexion, à la fermeture du canal audio et au repos.
- **Le coût :** au prochain appui, la sortie de veille plus la négociation eSCO prennent environ 0,9 s.
- **Pas d'interface publique pour désactiver ce comportement.** Il faudrait modifier l'IDF commun, ce qui est exclu.

### 2.5 Raccrochage : le canal audio se rouvrait

1. Le casque envoie `AT+CHUP`, puis `BVRA=0`.
2. IDF ferme alors le canal audio.
3. `requested` reste vrai jusqu'à la fin complète de l'appel, soit environ 15 s. Le gestionnaire d'état audio croit donc à une coupure et lève `sco_lost`.
4. `plus2_hfp_tick` rouvre le canal audio (`SCO lost, retry 1/3`) pendant toute la fin d'appel. La requête de fin d'appel ne passe plus.

### 2.6 La reconnexion automatique au casque ne réessayait pas

Un casque éteint au démarrage, ou trop loin (expiration de l'appel radio, erreur SDP 0x4), restait non relié jusqu'à une commande `a` sur la console.

## 3. Corrections flashées (`plus2_m6.py`)

**Section 18 :**
- **Notes :**
  - Plus de réponse A2DP ni de coupure du lien mains-libres.
  - Le canal audio se ferme dès la fin de l'enregistrement, ce qui rend l'envoi rapide.
- **Appui :**
  - Le canal audio est demandé dès l'appui, au lieu d'attendre 250 ms (`note_press`). On gagne 250 ms, en partie superposées à la sortie de veille.
  - Un appui court ou un réveil qui n'enregistre rien referme le canal au bout de 2 s de repos, au lieu de 120 s.
- **Appel lancé par le bouton A du M5 :** le canal audio n'est ouvert qu'une fois l'appel établi (`MUSE_VOICE_CALL_EV_READY`).
- **Appel lancé par le bouton du casque :** inchangé. IDF ouvre lui-même le canal audio sur `BVRA=1`, et le récupérer tout de suite reste le comportement prouvé. Ce soir, on peut donc comparer A/B le délai d'établissement entre les deux boutons.
- **Raccrochage :** le canal audio se ferme dès le raccrochage (`call_input`), avant la requête de fin d'appel. `sco_lost` n'est plus levé quand un raccrochage est en cours (`!stop_key`).

**Section 19 :**
- La reconnexion automatique réessaie toutes les 60 s quand Muse est au repos et que rien n'est relié, en cours d'appel radio ou en nouvelle tentative.
- `x` (déconnexion volontaire) arrête ces tentatives.
- Vérifié sur la carte : premier échec à 26,4 s, nouvelle tentative à 86,5 s.

**Conservé :** gain du micro casque 8/15 et atténuation de moitié (section 16), compteurs A2DP, paquets audio complets uniquement (section 17), coque à 11 faces (section 15).

## 4. Limites et suites

- **Pendant l'appel, Wi-Fi et canal audio doivent cohabiter.** La section 18 raccourcit l'établissement et la fin d'appel, mais pas la conversation. Un son haché reste possible : le débit mesuré avec le canal ouvert (20 à 26 Ko/s) est bien inférieur à ce qu'un appel demande (environ 130 Ko/s), voir `RAPPORT-TAMPON-2026-12-17.md`. Essais suivants :
  - mesurer CVSD 8 kHz (actuel) contre mSBC 16 kHz sur le même appel ;
  - essayer `esp_coex_preference_set(ESP_COEX_PREFER_WIFI)` pendant l'appel.
- **Veille sniff :** environ 0,9 s de sortie de veille reste au premier appui après 7 s de repos.
- **Serveur Muse :** 4 à 11 s avant la réponse texte.
- **Voix sur les notes :** le commentaire du SDK indique où brancher une synthèse vocale (`tts_data`, `decode`). Il faut un service de synthèse vocale qui renvoie du MP3. La mémoire est juste : environ 24 à 30 Ko libres en RAM interne, plus grand bloc de 20 Ko.
- **Tentatives de reconnexion :** casque absent, chaque tentative occupe la radio environ 5 s par minute, seulement au repos.

## 5. Test de ce soir

1. Allume le Shokz, déconnecté du téléphone. Le M5 le relie en moins d'une minute.
2. **Note :** maintiens A et parle tout de suite, puis relâche. La phrase transcrite à l'écran doit contenir le premier mot. La réponse reste du texte.
3. **Appel par le M5 :** écran réveillé, appui court sur A. On attend un appel établi en environ 2 s au lieu de 13. Parle, écoute, puis appui court sur A pour raccrocher : la fin doit être rapide.
4. **Appel par le bouton du casque :** même chose, pour comparer le délai d'établissement.
5. Lancer l'enregistrement du journal série juste avant (`mon2.py`).
