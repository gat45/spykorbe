# SPYKORBE pour M5StickC Plus2

## M2.1 · Relance de la détection BLE après un échec précoce

Profil expérimental pour la configuration du Plus2 avec Muse. Même pile BLE seule que M2, sans la sortie casque des versions M4. Construire depuis ESP-IDF 6.0.3 avec `bash compare.sh M2.1`. Le profil diffère de M2 uniquement par la relance de l’annonce après un échec de connexion NimBLE. Aucune modification du SDK installé, de l’identité de la carte, des confirmations ou du protocole.

Pour observer l’ajout dans l’application, fermer les autres clients BLE puis exécuter `python monitor.py 120`. Après `link.ble connect failed status=1`, rechercher `orb_ble retry after release` puis `advertising as MuseGadget` si la politique d’annonce le permet. L’absence de ce dernier message quand le M5 est déjà associé ou connecté peut être normale. Ne pas réinitialiser une association fonctionnelle pour tester.

Sur une carte non associée, Phone setup sur Off reste compatible avec la détection par Muse. Le réglage On et la fenêtre de dix minutes pour modifier les réglages protégés ont des durées distinctes. Le SDK désactive ce réglage à la fin de la configuration et au démarrage d’une carte déjà enregistrée. Voir [mesures et limites](TESTS.md).

## M4.4 · Routage après perte des écouteurs

Construire avec `bash compare.sh M4.4`. Une fois le casque connecté, choisir `h` pour les appels mains libres ou `p` pour écouter en A2DP avec le micro du M5. La commande `m` affiche le mode choisi. Les valeurs 0, 1 et 2 désignent respectivement le M5, HFP et A2DP. Vérifier séparément la liaison et le flux. Le mode choisi reste en mémoire vive jusqu’au changement explicite ou au redémarrage.

**Après une perte de liaison, le buzzer reste silencieux.** Pour revenir à la sortie du M5, terminer l’appel et utiliser `python casque.py x`. Cela déconnecte le casque sans effacer son appairage. En mode HFP un appel sans liaison reçoit du silence. Une reconnexion automatique de la liaison classique au même appareil redemande le mode choisi. Après épuisement des trois tentatives, sélectionner à nouveau le casque puis le mode. Pour une perte HFP seule avec A2DP encore connecté, terminer l’appel et réessayer `h`. La reprise en plein appel reste à vérifier.

Le scan présente les appareils sans nom avec un suffixe. Un nom reçu plus tard conserve le même numéro. La liste reste limitée à dix appareils. Une demande d’assistant vocal du casque en dehors d’un appel reçoit une indication de désactivation. Le démarrage de Muse reste sur A.

Tests sous Linux depuis ce dossier, avec les chemins des SDK préparés par `prepare.sh`.

```sh
python3 bluetooth/test_recovery.py "$M44"
python3 bluetooth/test_keys.py "$M44"
python3 bluetooth/test_quiet.py "$M41" "$M42" "$M44"
```

Le test sur ordinateur simule la radio et les écritures I2S. Les compteurs de signaux ne prouvent ni l’audibilité ni le silence physique du buzzer.

## M4.3 · Diagnostic des commandes Shokz

Construire avec `bash compare.sh M4.3`. Après avoir sélectionné le casque et activé HFP avec `h`, attendre `slc=1`. Utiliser `python casque.py watch` pour voir les événements durant une minute ou `python casque.py m` pour les compteurs cumulés depuis le démarrage.

- `control gain=speaker level=…` indique le niveau annoncé par le casque entre 0 et 15. Une hausse ou une baisse se déduit de deux valeurs successives. La synchronisation initiale peut aussi produire cet événement.
- `control answer`, `hangup`, `assistant` et `dial ignored` sont des commandes reçues du casque. Le diagnostic ne déclenche aucune action et ne journalise aucun numéro.
- Un bouton peut agir localement ou utiliser un autre profil. Aucun événement HFP ne permet de conclure à l’absence d’appui. Ce profil ne surveille pas AVRCP.

M4.3 reprend M4.2. Pendant un appel HFP le pilote envoie des bits nuls au buzzer tout en conservant la cadence I2S. `out_nonzero`, `out_above256` et `out_peak` caractérisent les échantillons remis à la pile HFP après réglage du gain. Ils ne mesurent pas le volume acoustique. Le test `python3 bluetooth/test_quiet.py /chemin/M4.1/esp32 /chemin/M4.2/esp32` compare les pilotes générés avec une écriture I2S simulée.


## M4.1 · Shokz et Muse en Wi-Fi

Construire avec `bash compare.sh M4.1`. Une fois le Plus2 en ligne, lancer `python casque.py b` pour retrouver les appareils mémorisés. Vérifier le suffixe avant de choisir le numéro. Pour l’entrée 0, utiliser `python casque.py 0 h m`. Si le casque est déjà connecté, `python casque.py h m` suffit. La commande `p` revient au micro du M5 avec sortie A2DP. La configuration BLE du téléphone reste indisponible sur ce profil.

Sur le Plus2 testé, M4.1 relu après écriture, mémoire de 100 cellules et World Model restaurés, Muse en ligne. Casque retrouvé et liaison de contrôle HFP établie (slc=1). Avant appel, 36 743 octets internes libres, plus grand bloc 34 816. Pour tester la voix, appuyer brièvement sur A, parler, raccrocher et vérifier les compteurs avec `python casque.py m`. Le contrôle HFP seul ne démontre pas le transport du son. Aucune connexion automatique au premier appareil trouvé.

Le lecteur NLMS est conservé. Un échantillon non fini interrompt la séquence. Un poids invalide empêche la sauvegarde pour préserver le dernier état valide.

Cible ESP32-PICO-V3-02, flash 8 Mo, PSRAM quad 2 Mo, ST7789 135 × 240.
Cette cible est différente du StickC Plus original à 4 Mo et du StickS3.
Le profil de référence vient du [SDK Muse](https://github.com/facebookincubator/muse-gadget-sdk/blob/5e011153dca517d7f75ac530ab868f083f38880d/esp32/components/muse/boards/board_m5stack_stickc_plus2.c).

## M4-HFP · micro du casque en appel Muse

Profil expérimental pour un Plus2 déjà configuré en Wi-Fi. Construction avec `bash compare.sh M4-HFP`, ESP-IDF 6.0.3. La [passerelle HFP](https://docs.espressif.com/projects/esp-idf/en/v6.0.3/esp32/api-reference/bluetooth/esp_hf_ag.html) utilise un lien SCO via HCI. Ce profil rétablit la construction du statut USB du SDK sans activer le provisionnement BLE.

- Dans `py -3.12 casque.py`, faire `s`, sélectionner le casque avec son chiffre, attendre `link=2`, puis choisir `h` avant tout `p`. Attendre `connection=3` et vérifier `slc=1` avec `m`. Une liaison A2DP déjà en lecture demande de faire `x` et de sélectionner à nouveau le casque.
- Démarrer l’appel mains libres avec A. Le canal vocal HFP est demandé à ce moment. Le micro du Plus2 reste la source si le canal de contrôle HFP n’était pas prêt au début. Une fois la source casque choisie, une interruption rend l’entrée silencieuse jusqu’à la fin de l’appel. Les notes longues et l’écoute hors appel restent locales. Les échantillons du micro interne ne sont pas mélangés à ceux du casque. Le périphérique I2S interne reste alloué.
- `m` affiche les paquets reçus, les échantillons livrés à Muse, les blocs au-dessus du seuil d’amplitude et les échantillons envoyés au casque. Un bloc actif ne prouve pas une reconnaissance de parole. Le son reste en mémoire volatile. Les commandes du casque ne démarrent pas un appel.
- Raccrocher avec A. `p` hors appel revient au mode A2DP et micro du M5. `x` déconnecte le casque. La sortie HFP est mono à 16 kHz en mSBC ou 8 kHz en CVSD. Deux files de 3 200 octets sont réservées en PSRAM. L’essai hôte vérifie les conversions de cadence, le silence et le débordement, sans simuler les radios.

## M3-BT · écouteurs Bluetooth sur Plus2 déjà configuré

`bash compare.sh M3-BT` construit le profil classique pour ESP32, avec Muse en Wi-Fi et le micro PDM interne. Installer ou rétablir M2 pour configurer le téléphone par BLE. Le profil M3-BT conserve les réglages enregistrés et désactive la configuration BLE. La commande USB de statut ne renvoie plus l’état du réseau sur cette première image. Aucun changement de compte, aucun effacement de la NVS.

Sur le PC relié au M5, lancer `py -3.12 casque.py` dans ce dossier. Placer les écouteurs en mode appairage, taper `s`, attendre la fin de la recherche, saisir le numéro du casque, attendre `link=2`, puis saisir `p`. Commencer avec un volume bas. `m` affiche les compteurs et la mémoire. `q` ferme la console en laissant le casque actif. `x` revient au buzzer. La sélection est à refaire après redémarrage. Une coupure anormale autorise trois essais de reconnexion au même appareil. Réactiver la sortie avec `p` si nécessaire. Si la liaison tombe, le buzzer peut reprendre la voix.

Le flux de Muse passe par le traitement vocal, respecte le mode muet et le volume, puis alimente une file mono de 100 ms. Le buzzer reçoit du silence pendant la diffusion et conserve le rythme des écritures I2S. Chaque canal utilise 3 descripteurs de 160 trames. La différence théorique sur les deux charges utiles DMA est de 7 680 octets. Le micro du casque demanderait une passerelle HFP. Le cortex passe à 100 cellules en communication et suspend la comparaison de populations. Après une seconde disponible il peut reprendre les essais à 200. Une sortie casque active maintient ce budget réduit, même entre deux phrases.

### Vérification physique

La partition a été vérifiée après écriture. Restauration du cortex et du World Model. Les écouteurs ont accepté SBC à 44 100 Hz stéréo. Les 58 752 échantillons du test vocal local ont été acceptés sans rejet dans la file et le son a été confirmé clair à l’écoute. Il restait 41 467 octets de RAM interne, un bloc de 40 960 et 225 416 octets de PSRAM. Ces mesures concernent le test local. Le retour utilisateur indique une réponse de Muse dans le casque. Le compteur USB restant à 58 752 lors du contrôle suivant, aucune deuxième réponse réseau distincte n’est démontrée par cette trace.

## M2 · version avec configuration BLE

`bash compare.sh M2` reprend L avec la surface native M1 et une tâche neuronale indépendante de LVGL. `bash compare.sh M1` isole le changement graphique. La construction sans argument conserve L comme référence. Le [banc A2DP](bluetooth/README.md) est une expérience séparée. M2 utilise NimBLE et conserve les appels Wi-Fi.

La section externe statique passe de 0x2216c à 0x1816c sur M1. Les 4 194 304 pixels de 256 images à 128 × 128 sont identiques en test hôte. Les autres tailles utilisent la mise à l’échelle de cette surface. En simulation sans affichage, M2 publie 300 observations à 100 ms et évalue 290 prédictions à une seconde.

Sur le Plus2 après vérification de la partition active, M2 a retrouvé 100 cellules, le World Model, le réseau Wi-Fi et le lien Muse. Au repos, 233 540 octets de PSRAM libre contre 192 948 sur L. Une fenêtre initiale a donné 56 783 octets internes libres, un minimum de 45 760 et un bloc de 47 104 octets. Les 128 prédictions correctes au repos égalent la référence constante. Le pic initial de calcul a atteint 91 912 µs. Le rendu physique et les conversations restent à évaluer.

## L · référence avec World Model

`bash build.sh` choisit L par défaut. `bash build.sh L` et `bash compare.sh L` appliquent le même profil. L reprend K avec le [modèle de demande matérielle](WORLD.md). Elle n’enregistre ni voix ni identifiant réseau dans ce modèle. Pour tester la lecture locale, `python monitor.py 18 --mp3`. Pour observer un appel lancé manuellement depuis le M5, `python monitor.py 120`. Un seul moniteur à la fois.

## K · appels vocaux expérimentaux

`bash compare.sh K` ou `bash build.sh K`. Sur écran réveillé, un appui court sur A démarre une conversation sur le service vocal de Muse et le suivant raccroche. Le micro écoute pendant l’appel et se coupe pendant la parole de Muse. Le compte et le serveur doivent accepter les appels. Un appui long reste une note avec réponse écrite. Le profil n’active ni A2DP ni service de synthèse tiers.

Le Plus2 n’utilise pas les appels PTT de la StopWatch. K supprime leurs deux anneaux de 160 000 octets, utilise une seconde en entrée et deux secondes en sortie, et vérifie à la compilation la place nécessaire pour recevoir une trame. Les grandes allocations d’appel sont réservées à la PSRAM. L’ancien tampon MP3 tiers de 128 Kio n’est créé que sur réception de données TTS. Cet ajustement ne convertit pas les réponses écrites en parole. En cas de liaison lente, des échantillons peuvent être perdus. Les messages d’erreur et compteurs de trames sont filtrés dans monitor.py.

## Versions I et J

Avec ESP-IDF 6.0.3, `bash build.sh I` prépare Muse I et les démos. `bash build.sh J` inclut la correction du banc audio. Les mêmes profils sont disponibles pour Muse seul via `bash compare.sh I` ou `bash compare.sh J`. Les deux chemins partagent `prepare.sh`. ORB_DIAGNOSTIC reste réservé aux anciens essais. Aucun script de compilation ne flashe la carte.

La version I installée a conservé l’appairage et le Wi-Fi. Au repos, 50 943 octets internes libres, plus grand bloc 40 960, minimum 40 048 et PSRAM libre proche de 336 660. Pendant une réponse, 50 803 octets internes libres. Ce sont des instantanés. La population observée est de 100 cellules.

Le banc `python monitor.py 48 --loopback` joue huit fréquences à huit gains de micro et rétablit ensuite le gain. Le 15 décembre, à 6 dB de gain, le micro du Plus2 a mesuré −58 dBFS à 1 kHz et −16 dBFS à 4 kHz. Cela inclut la réponse du micro et le couplage mécanique. Ne pas confondre avec une mesure de pression acoustique. Ne pas coller la carte à l’oreille.

Sur I, une note de 2,04 s a été acquittée. Pendant les 5,06 s de la réponse, les crêtes sont ensuite restées à zéro. Dans [start_tts du SDK](https://github.com/facebookincubator/muse-gadget-sdk/blob/5e011153dca517d7f75ac530ab868f083f38880d/esp32/components/muse/muse_chat_session.cpp#L2658-L2687), la lecture silencieuse cadence le texte. Les anciennes mentions de « réponse audio » dans les essais indiquent le chemin de lecture, sans prouver une voix. Le DSP ne synthétise pas le texte.

Le test local `python monitor.py 15 --mp3` de I n’a pas confirmé le décodage. Le fichier du SDK a été décodé sur ordinateur avec minimp3 (153 trames, 3,672 s). J réserve 128 000 octets au lieu de 320 000 pour ce seul test et signale les échecs d’allocation. L’autotest est indépendant des notes. Ne pas publier de journal brut.

## Deux images indépendantes

Pour isoler les problèmes de connexion, lancer `bash compare.sh A`,
`bash compare.sh B` ou `bash compare.sh C` depuis ce dossier sous ESP-IDF
6.0.3. Ce script compile uniquement le profil Muse choisi, sans accès série.

| Profil | Avatar | Wi-Fi TX | Seuil interne | Diagnostic |
|---|---|---:|---:|---|
| A | Muse officiel | 16 | 4096 | SDK d’origine |
| B | Orbe | 8 | 1024 | Télémétrie de l’Orbe |
| C | Orbe | 8 | 1024 | Événements BLE, RAM DMA et scan Wi-Fi prolongé |

Le Plus2 n’expose pas les options de transfert des instructions et des
données constantes en PSRAM nécessaires aux piles de configuration du
StickS3. Ces piles restent internes. Les valeurs DMA sont des instantanés
en octets. Les variantes modifient plusieurs paramètres à la fois et ne
permettent donc pas d’attribuer un changement à un seul paramètre.

- demo contient un banc visuel sans réseau, sans micro et sans écriture
  volontaire en flash. Le moteur commun utilise des entrées synthétiques.
  A déclenche une réaction et B masque ou affiche la population et les
  onze barres F0 à F10. L'anneau suit une croissance mesurée. Le tampon
  image est en PSRAM, les transferts écran utilisent des bandes de 12 lignes
  en RAM interne. La démo ne gère pas la mise en veille sur batterie.
- muse contient l'application Muse avec le pilote Plus2 du SDK et l'avatar
  SPYKORBE. Aucun jeton personnel inclus. L'appairage demande une configuration
  séparée. Les boutons conservent leurs fonctions Muse.

Les deux tables de partitions diffèrent. Ne jamais mélanger leurs fichiers.
Les fichiers flasher_args.json donnent les adresses de chaque jeu.
Aucune sauvegarde de la carte dans ce dépôt. Conserver séparément et
en privé l'image originale intégrale avant tout changement de partitions.

## Reproduire sans carte

Sous Linux, activer ESP-IDF 6.0.3 pour esp32, puis lancer bash build.sh
dans firmware/m5stick-plus2. Le script télécharge le SDK épinglé, construit
les deux versions et affiche le chemin du répertoire de travail. Utiliser
bash simulate.sh suivi de ce chemin avec QEMU Espressif 9.2.2 du 9 novembre 2026.
La révision ECO3 est simulée par un fichier local de 124 octets. Aucun port
série ni eFuse de carte n'est utilisé par ces scripts.

Le test de la démo emploie la même scène, les mêmes poids et une surface
RGB565 135 × 240. Les boutons sont simulés et les appels SPI désactivés.
Les images PNG sont des captures du tampon virtuel en mémoire. La version
Muse avec pilotes réels démarre dans QEMU puis s'arrête sur esp_phy_enable
à l'initialisation du Wi-Fi. Seule la démo passe le contrôle graphique.
Le test QEMU ne mesure ni la radio, ni la batterie, ni la qualité de l’affichage physique.
Sur la démo ESP32 simulée, le test du 15 décembre 2026 a relevé
6 895 pixels allumés à 100 neurones, puis une croissance à 200 avec
`pulse=8` et un retour à 100. Le mode normal de Muse sur carte a été
testé séparément, avec restauration des poids après redémarrage.

## Mémoire et liaison au téléphone

Avec Muse, le moteur conserve en NVS un enregistrement de 268 octets dans
`spykorbe/brain1` avec les 64 poids du prédicteur, la taille choisie, une
version et une somme de contrôle. Première sauvegarde après au moins
30 secondes et 128 observations. Ensuite, délai minimal de 15 minutes entre
écritures au cours de la session. Les modifications récentes peuvent donc être
perdues à l’arrêt. Le rappel des 16 dernières poses reste volatil. L’effacement
des données lors de l’appairage ou du changement de compte peut aussi retirer les poids.

Sous Windows, installer pyserial pour Python 3.12 et lancer
`Connecter-Muse.cmd` depuis ce dossier. Le jeton SDK personnel est transmis
à la carte par USB. Dans l’application Muse, activer les appareils
communautaires en mode développeur puis ajouter le M5 depuis Devices.
Voir le [diagnostic iPhone et les variantes de compilation](DIAGNOSTIC-IOS.md).
