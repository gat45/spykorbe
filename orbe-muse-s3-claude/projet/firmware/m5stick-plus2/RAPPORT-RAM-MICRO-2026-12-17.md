# Rapport RAM : micro interne et buzzer — 17/12/2026

## Pourquoi ils sont coupés
- M4.5 (`plus2_exclusive.py`) supprime volontairement le micro PDM et le buzzer : le son passe uniquement par le casque.
- Ça libère les deux contrôleurs I2S et leurs tampons DMA, qui doivent être en RAM interne.
- M6 et le tout-en-un partent de M4.5 (`build-allinone.sh` → `prepare.sh M4.5`).

## Ce que coûtent le micro et le buzzer (calcul d'après le code, pas mesuré)
| Élément | Réglage | RAM interne DMA |
|---|---|---|
| Micro PDM (I2S0, 16 bits stéréo) | SDK d'origine : 6 × 240 trames | 5 760 o |
| Micro PDM | réduit comme `plus2_headset.py` : 3 × 160 trames | 1 920 o |
| Buzzer (I2S1, 16 bits stéréo) | SDK d'origine : 6 × 240 trames | 5 760 o |
| Buzzer | réduit : 3 × 160 trames | 1 920 o |

À ajouter : quelques centaines d'octets pour les descripteurs et les structures des pilotes.

Sources : `boards/board_m5stack_stickc_plus2.c:353-369` du SDK 5e011153, `plus2_headset.py:83-84`. La taille par défaut des canaux est celle d'ESP-IDF (`I2S_CHANNEL_DEFAULT_CONFIG`).

## La RAM interne mesurée sur la carte
| Image | Situation | RAM interne libre | Minimum |
|---|---|---|---|
| I | au repos | 50 943 o | 40 048 o |
| M4.1 | avant appel, casque relié | 36 743 o | — |
| G (Orbe) | en ligne | 45 547 o | 34 788 o |
| s22 (tout-en-un, M4.5) | appel sur le canal musique (A2DP) | — | **≈ 9 Ko** |

## Conclusion
- Pendant un appel en A2DP, il ne reste qu'environ 9 Ko de RAM interne au plus bas.
- Rendre le micro réduit coûterait environ 2 Ko : il resterait à peu près 7 Ko au plus bas. C'est faisable sur le papier, mais très juste.
- Avec les réglages d'origine (5,8 Ko), il ne resterait qu'à peu près 3 Ko : il y a un risque de plantage. Ce n'est pas acceptable.
- Rendre aussi le buzzer ajoute la même chose. Il n'apporte rien quand le son passe par le casque : il faut le laisser coupé.
- Sur l'appel en HFP, le micro du casque fonctionne (crête 29 205). C'est le chemin prévu par M4.5 pour que Muse t'entende.

## Ce qui reste à vérifier avant tout changement
1. Trouver ce qui fait descendre la RAM interne à 9 Ko pendant l'appel A2DP : la pile A2DP/SBC, le Wi-Fi ou les tâches.
2. Si on rend le micro, le faire seulement en 3 × 160 trames, et seulement sur le canal musique.
3. Mesurer le minimum de RAM sur la carte avant de le garder.

## Les chiffres de l'autre IA
- Elle annonce 35,9 Kio (M4.1) puis 84,3 Kio (M4.4, sans Wi-Fi). Ces deux mesures viennent de firmwares différents : l'écart n'est pas dû au Wi-Fi seul.
- Je n'ai pas retrouvé ces deux chiffres dans le dépôt local.

## Ce qui fait tomber la RAM à 9 Ko (journal s22, 17/12)
- **Le déclencheur** : le casque prend les paquets moins vite que la M5 ne les envoie. Le Bluetooth signale alors des bouchons : des centaines de lignes `l2cab is_cong_cback_context` à partir de t=242 s.
- **La file d'envoi A2DP grossit** : Bluedroid garde jusqu'à 27 paquets en attente (`MAX_OUTPUT_A2DP_SRC_FRAME_QUEUE_SZ`, `btc_a2dp_source.c:119`). Chaque paquet est réservé à **4 112 octets** fixes (`BTC_MEDIA_AA_BUF_SIZE`, `:85`), même s'il ne contient qu'environ 1 Ko de son. Cela fait 27 × 4 112 ≈ **111 Ko** au maximum.
- **La mémoire mesurée suit exactement** : à t=248 s, la PSRAM passe de 116 Ko à 12 Ko (−104 Ko, soit environ 26 paquets), et la RAM interne de 26 Ko à 9 Ko. Puis `BT_OSI: malloc failed size=4112 … TxCnt 26` : la file est pleine, il n'y a plus de place. On voit la même chose à t=308 s.
- **Quand les bouchons cessent**, la file se vide et tout remonte (int 26 à 29 Ko, PSRAM 116 Ko).
- **Ni le micro ni le buzzer** ne sont en cause. Muse non plus.

## Corrections possibles, de la moins risquée à la plus risquée
1. **Réduire la file à 8 paquets** : environ 33 Ko au maximum au lieu de 111 Ko, et moins de retard dans le son. En échange, la M5 jetterait plus tôt des paquets pendant un bouchon. Cela demande une copie corrigée de `btc_a2dp_source.c` générée à la compilation, comme le banc `bluetooth/` le fait déjà. On ne toucherait pas à l'ESP-IDF partagé.
2. **Réduire la taille d'un paquet à environ 1 100 octets** : la quantité de son envoyée par paquet est déjà plafonnée par le casque (`:816`). La RAM est divisée par environ 4, sans rien changer d'autre.
3. **Moins de débit** (SBC mono, réglage de compression plus bas) : moins de bouchons au départ.
4. **Cause de fond** : le Wi-Fi et l'A2DP se partagent la même radio. La file grossit quand le Wi-Fi occupe l'antenne.

## s23 flashée (17/12, soir)
- **La correction réellement faite** : seulement la taille des paquets, 4 112 → 1 296 octets, soit 35 Ko au plus pour 27 paquets.
  - On garde la file à 27 : la réduire à 8 aurait étouffé l'encodeur, car le compteur de trames utilise la même limite.
  - On reste au-dessus de 1 024 octets : en dessous, les paquets iraient en RAM interne au lieu de la PSRAM.
  - Section 23 de `plus2_m6.py`, et `bluetooth/test_sbc.py` mis à jour : le test passe.
- **Image** : `images-claude/Muse-Plus2-M5-toutenun-M6-s23-a2dpbuf.bin`, sha `3c7090ee9096a31740a6ac2f5d1e430931c6c0854da1059c3d0ce2e377d446c0`. Pour revenir à s22 : sha `9c612c19…`, à flasher à 0x20000.
- **Démarrage** : pas de plantage. Wi-Fi connecté, Orbe actif, radio Bluetooth prête. RAM interne au repos 30 Ko, minimum 17 Ko.
- **Test d'appel A2DP non fait** : le serveur Muse renvoie HTTP 502 à chaque essai, et la panne est confirmée aussi sur le téléphone.
- **À faire quand Muse revient** : un appel par le canal musique avec les Shokz, en regardant `psram=` et `int=` pendant les bouchons, et l'absence de `malloc failed`.

## s23 après le retour de Muse (17/12, ~21 h)
- La M5 n'a pas redémarré : 21 min de fonctionnement, appel de l'utilisateur compris.
- **RAM interne au plus bas depuis le démarrage : 17 Ko** (s22 : 9 Ko). Libre après l'appel : 20,6 Ko, PSRAM 121 Ko.
- Canal musique : `pcm=1033408` (environ 64 s de voix), `dropped=0`, `under=135`. Les coupures viennent du son de Muse qui arrive en retard par le Wi-Fi, pas d'un manque de mémoire.
- Muse n'entend que du silence : sur le canal musique, la voix vient du micro de la M5, qui ne renvoie que des zéros depuis M4.5. Aucune voie ne transporte ta voix dans ce mode.
- Le journal de l'appel est perdu (port USB coupé de 20 h 49 à environ 21 h 10).

## Débit radio pendant un appel (analyse, 17/12 soir)
- **Ce que demande Muse par le Wi-Fi :** sa voix arrive en PCM 24 kHz encodé en base64, soit environ 64 Ko/s quand il parle. Le micro en demande autant dans l'autre sens (RAPPORT-LATENCES §1).
- **Ce que le Wi-Fi obtient pendant que le canal musique tourne :** 12 à 15 Ko/s mesurés à l'envoi des notes. La voix de Muse arrive donc 4 à 5 fois trop lentement : d'où `under=135`, le son haché et le retard qui s'allonge.
- **Ce que prend le canal musique aujourd'hui** : ESP-IDF choisit 44,1 kHz en stéréo jointe, avec un réglage de compression (bitpool) de 53 (`bta_av_co.c:95-106`, `:416`). Cela fait des trames SBC de 119 octets, 344 fois par seconde, soit **environ 41 Ko/s** de temps d'antenne Bluetooth en continu, même quand Muse se tait. Or la voix de Muse n'est qu'en mono 16 kHz.
- **Le levier disponible dans ESP-IDF 6.0.3 :** `esp_a2d_source_register_stream_endpoint()` (`esp_a2dp_api.h:605`) déclare, avant la connexion, ce que la M5 accepte d'envoyer : mono seulement, bitpool maximal choisi. Un casque est obligé d'accepter le mono en SBC.
  - mono, bitpool 32 : trame de 72 octets, environ 25 Ko/s (−40 %) ;
  - mono, bitpool 20 : trame de 48 octets, environ 16,5 Ko/s (**−60 %**), suffisant pour une voix à 16 kHz.
- **Deuxième levier :** suspendre le canal musique quand il n'y a rien à jouer, comme pendant que tu parles ou que Muse réfléchit. L'antenne reste alors libre pour le Wi-Fi.
- **Ce qui reste incertain :** combien de débit Wi-Fi ces deux leviers rendent. Il faut le mesurer, avec la ligne `note up … KB/s` et le compteur `under`. Si la limite vient de TCP (16 Ko par aller-retour), le gain sera moindre.
- **Le Wi-Fi ne peut pas être coupé** : Muse n'existe qu'à travers lui dans ce firmware.
