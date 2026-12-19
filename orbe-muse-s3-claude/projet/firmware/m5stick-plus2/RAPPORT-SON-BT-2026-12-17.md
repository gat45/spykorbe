# Son Bluetooth M6 : causes trouvées et corrections (17/12/2026)

Carte M5StickC Plus2 + casque Shokz OpenRun Pro 2. Image testée :
`images-claude/Muse-Plus2-M5-toutenun-M6.bin`, sha256
`a23d273515d961dbf76ee9bbb4238825697fb1b9bd22ed91a9600480d082ad4e`
(chaîne `M6=1 build-allinone.sh`, sections 1 à 17 de `plus2_m6.py`).

> **Correction du 17/12 au soir.** La partie A2DP de ce rapport (§2) repose sur une erreur : la réponse d'une note est du texte seul, cadencé par du silence (SDK `start_tts`, README l. 99). Les sections 14 et 16 transmettaient donc du silence. Elles sont annulées par la section 18. Voir [RAPPORT-LATENCES-2026-12-17.md](RAPPORT-LATENCES-2026-12-17.md).

## 1. Craquement « vinyle » et voix hachée en HFP — cause trouvée (section 17)

- **Preuve dans la source** ESP-IDF 6.0.3, `bta/hf_ag/bta_ag_sco.c`, événement `BTA_AG_SCO_CI_DATA_E` :
  - Bluedroid appelle notre `outgoing()` dans une boucle `while (TRUE)`.
  - La boucle ne s'arrête que si on renvoie moins qu'un paquet complet, ou si `BTM_WriteScoData` refuse.
  - La file d'envoi SCO accepte jusqu'à 20 paquets (`BTM_SCO_XMIT_QUEUE_HIGH_WM`, `btm_int.h`).
- **Notre bug :** `outgoing()` renvoyait toujours un paquet complet et bouchait les trous avec des zéros. À chaque paquet reçu du casque, la file se remplissait de silence intercalé entre les morceaux de voix.
- **Référence :** l'exemple officiel `examples/bluetooth/bluedroid/classic_bt/hfp_ag/main/bt_app_hf.c` renvoie 0 tant qu'un paquet entier n'est pas prêt (« data not enough, do not read »).
- **Correction :** même règle. On n'envoie que des paquets de voix complets, sans remplissage. Un amorçage de 50 ms est fait avant le premier paquet.

## 2. Réponse inaudible en A2DP alors que les données passent (section 16)

- **Mesure du 17/12, section 14 :**
  - le flux SBC était actif à 44,1 kHz ;
  - `pcm=234760`, `dropped=0` ;
  - aucune erreur `BT_OSI` pendant les réponses.
  - L'utilisateur n'a pourtant rien entendu.
- **Différence avec le test qui marchait le 16/12 (M4.4, commande `p`) :** `p` coupait la liaison de contrôle HFP avant de lancer l'A2DP, alors que la section 14 la laissait ouverte.
- **Correction :**
  - à la fin d'un enregistrement, la liaison HFP est coupée et la réponse part en A2DP ;
  - 1,5 s après le retour au repos de Muse (commande `v`), l'A2DP est suspendu et la liaison HFP rétablie ;
  - un compteur `A2DP reply in= nonzero= peak=` est ajouté au journal.
- **Statut :** pas encore vérifié à l'oreille, car le casque était injoignable pendant les deux derniers essais (`page timeout`, `conn cnf error 0x4`).

## 3. Micro saturé quand la voix monte (section 16)

- **Mesure :** crête bloquée à -12,3 dBFS après la division par 4, soit environ 31 700 avant division. Les échantillons arrivent donc déjà écrêtés du casque.
- Les 30 dB de gain affichés par Muse ne s'appliquent pas au micro HFP (`muse_audio_read` court-circuite le gain quand `plus2_hfp_read` répond).
- **Correction :**
  - à chaque connexion HFP, la carte envoie `esp_hf_ag_volume_control(..., TARGET_MIC, 8)` (AT+VGM=8 sur 15) ;
  - l'atténuation logicielle passe de 1/4 à 1/2.
- **Statut :** à mesurer. Si le casque ignore VGM, la crête restera autour de -6 dBFS et le signal restera écrêté.

## 4. Mémoire interne pendant le test MP3 (constat)

- Au test `m` (MP3), il y a eu des centaines d'erreurs `BT_OSI: malloc failed size=4112`, avec `free=13879` et `largest_block=3712`, ainsi que `btc_media_aa_prep_sbc_2_send no buffer`.
- Résultat : `dropped=50068` sur 58 752 échantillons.
- `CONFIG_BT_ALLOCATION_FROM_SPIRAM_FIRST=y` est déjà actif. Le tas par défaut (PSRAM comprise) était presque plein pendant le décodage MP3 : 117 Ko de PCM plus le décodeur, en plus de Muse connecté.
- Ces erreurs n'apparaissent pas pendant les réponses de Muse. Elles expliquent toutefois pourquoi le son de test ne passe plus avec le Wi-Fi et Muse actifs, alors qu'il passait le 16/12 avec le Wi-Fi coupé.

## 5. Recherches externes

- [esp-idf #6218](https://github.com/espressif/esp-idf/issues/6218) : taille erronée du tampon de sortie HFP AG.
- [esp-idf #6503](https://github.com/espressif/esp-idf/issues/6503) : SCO qui se ferme après des ouvertures et fermetures répétées.
- [esp32.com t=28057](https://www.esp32.com/viewtopic.php?t=28057) : HFP AG sur HCI, la sortie SCO perd des données (page bloquée aux lecteurs automatiques).
- [arduino-esp32 #12450](https://github.com/espressif/arduino-esp32/issues/12450) : le callback de sortie n'est jamais appelé ; problème d'empaquetage propre à Arduino.
- [Exemple A2DP source](https://github.com/espressif/esp-idf/blob/master/examples/bluetooth/bluedroid/classic_bt/a2dp_source/README.md) : l'A2DP source peut fonctionner en même temps que le HFP.
- **`orbe-optimise/rea/REA-DRIVERS.md` (F-REA-4) :**
  - dans IDF 6.0.3, `esp_hf_ag_register_data_callback` et `esp_hf_ag_outgoing_data_ready` ne sont plus déclarés dans le header public ;
  - la nouvelle API est `esp_hf_ag_register_audio_data_callback`, `esp_hf_ag_audio_buff_alloc` et `esp_hf_ag_audio_data_send`, avec `preferred_frame_size` ;
  - le portage `drivers/hfp/hfp_platform_esp.c` la met en œuvre, mais il n'a jamais été exécuté sur la carte. C'est la solution de secours si la section 17 ne suffit pas.

## 6. À faire

1. Test casque allumé :
   - note : vérifier `A2DP reply nonzero>0` dans le journal et le son à l'oreille ;
   - appel direct par le bouton du casque : son HFP sans craquement ;
   - crête du micro sous -6 dBFS.
2. Autopilote : après un échec de connexion (`page timeout`), il ne réessaie pas. Il faut l'envoyer à la main (`>headset=a`) ou ajouter des tentatives périodiques.
3. `RAPPORT_CONSOLIDE` P0-8 (A2DP qui garde 100 neurones) : à mesurer une fois le son validé.
