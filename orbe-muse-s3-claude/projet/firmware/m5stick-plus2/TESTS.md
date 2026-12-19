# M5StickC Plus2 et Muse sur iPhone

Essais du 15 décembre 2026 avec ESP-IDF 6.0.3 et le [SDK Muse](https://github.com/facebookincubator/muse-gadget-sdk/tree/5e011153dca517d7f75ac530ab868f083f38880d/esp32). Même carte ESP32, flash 8 Mo, PSRAM 2 Mo. Images relues après écriture. L’utilisateur a constaté le même échec immédiat dans Muse à chaque essai.

| Tag | Variante | RAM interne libre au démarrage (octets) | PSRAM libre (octets) | AP au premier scan |
|---|---|---:|---:|---:|
| plus2/test-A | SDK officiel sans Orbe | 39 035 | 875 284 | 0 |
| plus2/test-B | Orbe, 8 tampons TX, seuil interne 1 024 octets | 67 099 | 787 936 | 0 |
| plus2/test-C | B avec traces BLE/DMA et scan actif 30–180 ms par canal | 66 887 | 788 272 | 0 |

La réinitialisation de l’appairage en B était manuelle. L’échec existe déjà en A. Plusieurs paramètres changent entre A et B, ce qui empêche d’attribuer le gain de mémoire à un seul changement.

En C, la liaison dure 269 ms. MTU 23, aucun événement MTU, aucun abonnement et aucune lecture ou écriture dans les compteurs Link. Motif NimBLE 531 (0x213, fin demandée par le pair). Mémoire DMA libre identique aux deux relevés, 49 767 octets, plus grand bloc 47 104. Ces compteurs ne couvrent pas toute la découverte GATT. Ils ne donnent pas la raison de la décision côté téléphone.

## Portages

### Contrôle radio et correction du scan

Avec `bash compare.sh D`, le démarrage de Muse est remplacé par trois scans Wi-Fi sans BLE, puis un arrêt du Wi-Fi et un serveur GATT en lecture seule. L’écran reste éteint. Sur la carte, les scans par défaut, actif 100–300 ms et passif 300 ms ont trouvé chacun deux points d’accès en 2 501, 2 400 et 4 300 ms. La lecture GATT locale a renvoyé M5-OK. NimBLE a accepté le démarrage des annonces. Le nom M5-Radio n’a pas été vu sur l’iPhone et le moniteur USB a subi une coupure. Aucune lecture distante confirmée.

Avec `bash compare.sh E`, Muse et l’Orbe reprennent la configuration C. Au démarrage sans réseau enregistré, le gestionnaire de veille veut déconnecter la station alors que la découverte des réseaux s’exécute hors du verrou de configuration. E reporte uniquement la veille lorsque le drapeau SCAN_REFRESH_RUNNING est actif. Les déconnexions explicites restent disponibles. Le journal a confirmé ces reports entre 2,1 et 8,1 s. Le scan a retrouvé deux points d’accès en 6 219 ms contre zéro en 119 ms sur C. La détection ne valide ni une association Wi-Fi ni une session Muse. RAM interne libre au démarrage 66 771 octets, PSRAM libre 788 272 octets, mémoire Orbe restaurée à 100 neurones.

### Appairage Android et comparaison iPhone

Sur E, l’utilisateur confirme le succès sur Android. Après une liaison de 325 ms fermée avec le motif 531, la suivante dure 57 172 ms, négocie une MTU de 256, active les notifications et transmet pairing_client_hello puis pairing_confirmed. Le serveur compte 11 écritures sans erreur. Le deuxième scan retrouve deux réseaux en 6 229 ms. Après redémarrage, la carte indique Wi-Fi connecté, Muse en ligne et appairage enregistré.

Sur C avec l’iPhone, aucune souscription ni écriture Link avant déconnexion. La différence se situe avant le premier message d’appairage. Le motif 531 apparaît aussi après la session réussie. Il ne suffit donc pas à caractériser un échec. La MTU finale de 23 ne prouve pas une incompatibilité. La plateforme vient des retours de l’utilisateur, sans identification du système par la carte. Les versions diffèrent, il manque une comparaison à firmware et état initial identiques. Préserver l’appairage fonctionnel.

### Compatibilité iPhone

L’utilisateur confirme que Muse fonctionne également sur iPhone une fois la carte configurée depuis Android avec le même compte. Cela valide cet usage, sans démontrer que l’iPhone peut effectuer seul la configuration initiale. F et G conservent le Bluetooth de E.

Les tickets iPhone [99](https://github.com/facebookincubator/muse-gadget-sdk/issues/99) et [101](https://github.com/facebookincubator/muse-gadget-sdk/issues/101) décrivent respectivement une absence de découverte et une boucle après get_device_info. Ici le M5 a enregistré une connexion mais aucune écriture Link pendant l'essai iPhone. Dans les huit variantes de ble_server.c examinées, aucun ajout explicitement lié à iOS ou CoreBluetooth ne justifie de modifier le partage des services GATT. Le premier motif 531 sur Android précède lui aussi une reconnexion réussie.

### F — Tampons vocaux du Plus2

Pendant les essais sur E, la carte était en ligne, avec environ 154 240 octets libres en PSRAM. Les traces montrent trois échecs de connexion par manque de mémoire, dont deux suivis de turn failed. Le débit de capture au démarrage ne suffit pas à valider la transmission.

La variante `bash compare.sh F` conserve E et active uniquement le profil compact du SDK. À 16 kHz, le tampon MP3 passe de 512 à 128 Kio, la file du micro de 8 à 2 s et la file de sortie de 2 à 1 s. La réduction théorique cumulée est de 617 216 octets. Ces deux secondes concernent la file en attente de connexion, sans limiter une phrase à deux secondes. Sur liaison lente, surveiller mic backlog full. Le moniteur ne conserve que des événements prédéfinis et des mesures numériques.

Sur 772 branches par défaut de forks publics examinées, 770 reprennent un pilote Plus2 et un profil Plus2 présents dans l’historique officiel. Deux n’ont pas ces fichiers. Pour les chemins communs, 8 serveurs BLE, 15 gestionnaires Wi-Fi et un fichier d’appairage diffèrent de cet historique. La comparaison porte sur les chemins examinés, sans validation matérielle des forks.

Sur F, 1 407 668 octets de PSRAM disponibles au démarrage puis environ 342 000 en ligne. Plusieurs messages vocaux sont acquittés et une réponse audio est reçue. Le retour utilisateur confirme la compréhension mais la réponse reste inaudible. Une autre allocation peut toujours échouer, celle des 480 000 octets de copie locale pour renvoi d’une note de 15 s. Le SDK poursuit en direct lorsque la session est prête.

### G — Sortie sur buzzer passif

Le pilote Plus2 applique une amplification six fois au lieu de deux pour les petits signaux et une compression progressive au-delà de 12 000. Test de monotonie sur les 32 769 amplitudes absolues, plafond numérique 30 667. Un bref signal de démarrage passe par le réglage de volume et les fonctions de sourdine. Le moniteur rapporte les crêtes après écriture I2S, les échecs et les causes de sourdine, sans enregistrer le son.

### H — DSP du SDK, essai hors carte

G laisse une voix faible ou déformée selon le retour utilisateur. H active speaker_speech_chain et retire le gain de G après le limiteur. Le SDK applique par défaut un passe-haut à 700 Hz, une compression 4:1 et une limite à −1 dBFS. Les réglages DSP sauvegardés peuvent remplacer ces valeurs. Aucun égaliseur propre au buzzer n’a été calibré.

Depuis le répertoire du SDK esp32/components/muse modifié par H, compiler avec `gcc -O2 -I. /chemin/vers/test_speech.c muse_spk_dsp.c -lm -o /tmp/test_speech` puis lancer le binaire. Sur des sinusoïdes d’une seconde à 16 kHz, mesure RMS de la seconde moitié avec les valeurs par défaut. Par rapport à G, H réduit de 49,25 dB le 150 Hz d’amplitude 2 000, augmente de 4,44 dB le 2 kHz d’amplitude 500 et réduit de 4,23 dB le 2 kHz d’amplitude 12 000. Ces mesures numériques précèdent le buzzer. La qualité acoustique reste à vérifier. Compilation ESP32 réussie. H non flashée pour préserver la connexion.

### Comparaison des sources

- [EvenG2 Hub](https://github.com/GOB52/EvenG2-Muse-Hub-M5/blob/1544f10196fdfdfae9f91577bae8534f93396459/hub/sdkconfig.hub-cplus2) active CONFIG_MUSE_HATCH_COMPACT_BUFFERS pour réduire les tampons vocaux sur 2 Mo. Le problème décrit arrive en session de chat. Aucun effet établi sur le premier contact BLE.
- [M5Stack UserDemo](https://github.com/m5stack/M5StickCPlus2-UserDemo/blob/ffbf214436/src/test/test_wifi.cpp) passe en station et déconnecte avant le scan. [Arduino ESP32 2.0.7](https://github.com/espressif/arduino-esp32/blob/2.0.7/libraries/WiFi/src/WiFiScan.cpp) utilise esp_wifi_scan_start en mode non bloquant avec 100–300 ms par canal par défaut. Muse utilise le même appel en mode bloquant.
- Pour BLE, relever la découverte des services et caractéristiques avec un client GATT indépendant sur le même iPhone avant de modifier les paramètres de sécurité.

## 16 décembre 2026 · M4.4 et OpenRun Pro 2

Sur le Plus2, M4.3 a été vérifiée avant écriture. M4.4 a été relue à 0x20000 avec empreinte conforme. Le Wi-Fi était désactivé et Muse indiquait déjà « Ready to pair » avant la mise à jour. Au redémarrage, restauration du cortex à 100 cellules et du World Model. Premier relevé de mémoire interne libre de 86 275 octets et de PSRAM libre de 1 254 884 octets, sans charge Wi-Fi.

Le casque a été détecté en mode appairage, associé puis retrouvé dans la liste des appareils mémorisés après déconnexion volontaire. Le test MP3 local a alimenté la file A2DP avec 58 752 échantillons, aucun rejet, pour une sortie configurée à 44,1 kHz stéréo. L’utilisateur a confirmé une voix claire dans les Shokz pendant cet extrait. Cette écoute valide la sortie A2DP pour ce test local. La qualité en appel mains libres HFP reste à vérifier sur M4.4.

Une seconde connexion en HFP a atteint slc=1 avec annonce initiale du volume 9/15. Aucun événement de bouton supplémentaire observé durant la première fenêtre. Perte de liaison signalée par le contrôleur (raison 1), trois tentatives infructueuses, route=1 conservée. Sans session Muse, aucun flux SCO de microphone ouvert pendant cet essai. La perte ne démontre pas une panne des boutons.

La sélection manuelle du casque mémorisé puis la commande h ont ensuite rétabli la liaison de contrôle. Le nouveau niveau 9/15 annoncé à la connexion est compté comme une synchronisation, sans en déduire un appui.

## 16 décembre 2026 · Suivi BLE iOS [#3](https://github.com/gat45/muse-spyke-orbe/issues/3)

L’extrait iOS de l’issue montre une détection à −49 dBm et deux demandes de connexion. Il ne contient pas la fin de ces demandes. Une demande de connexion côté central ne prouve ni l’établissement de la liaison ni la découverte GATT. Le service annoncé correspond à SVC_UUID dans main/ble_server.c du SDK épinglé. Le nom complet est livré dans la réponse au scan.

Le dernier flash vérifié était M2, image du commit 595b8aa, SHA-256 7bbe1ab7cc02909e7499b31a5992aaa8dea132b1619ed936e6e226347e7d3c26. Cette image est antérieure aux profils M3-BT et M4-HFP. L’image archivée est inchangée. Le profil Plus2 M2 utilise NimBLE et un contrôleur BLE seul. M4.4 utilise le Bluetooth classique seul. Une comparaison BLE et HFP simultanés nécessiterait un autre profil. L’image exacte au moment du journal iOS n’est pas identifiée par cet extrait.

Observation USB de 105 s sur Plus2, Wi-Fi désactivé, état Ready to pair au début et à la fin. Huit relevés de 100 cellules, pic de calcul par fenêtre de 4 494 à 4 583 µs. RAM interne libre 64 675 octets, minimum 53 656, plus grand bloc 57 344, PSRAM libre 1 270 420. Aucun événement de connexion, échec de connexion, abonnement ou déconnexion relevé. Aucune action du téléphone confirmée pendant cette fenêtre. Ces données au repos ne mesurent pas la charge pendant une tentative.

Pour corréler un nouvel essai, lancer `py -3.12 monitor.py 120` et noter le décalage entre le début du relevé et la demande de connexion sur iOS. Tester un seul central à la fois. Conserver les événements de liaison, MTU, abonnement, écritures Link et déconnexion avec les résultats CoreBluetooth. Un scanner qui se contente de découvrir les services peut laisser les compteurs Link à zéro. Ne publier ni identifiant personnel, ni secret, ni contenu GATT. L’issue reste ouverte.

### Découverte sur iPhone et comparaison du SDK officiel

Sur M2, nRF Connect affiche l’annonce. L’utilisateur a signalé une apparition dans Muse après fermeture du scanner, puis de nouveau une liste vide. La visibilité est intermittente. Le scan ne prouve pas une connexion GATT. Dans le serveur ESP32, `start_advertising` revient immédiatement lorsqu’une liaison est déjà ouverte. Un scan seul ne suffit pas à démontrer qu’un autre client occupe la liaison.

L’[issue officielle 99](https://github.com/facebookincubator/muse-gadget-sdk/issues/99) décrit un symptôme similaire sur ESP32-C3 avec découverte des services dans nRF Connect. La [101](https://github.com/facebookincubator/muse-gadget-sdk/issues/101) concerne un stade ultérieur, quand Muse échange déjà des messages. Le [lecteur Swift public](https://github.com/facebookincubator/muse-gadget-sdk/blob/1790959de207a3d1b8ed624fbb3863eb0c0273d6/ios/musegadgetstest/Sources/GadgetLink.swift) est celui de Muse Gadgets Test. Il conserve le nom annoncé et tient compte du cache GAP d’iOS. Le filtre de l’application commerciale reste inconnu.

[Comparaison de 23 commits](https://github.com/facebookincubator/muse-gadget-sdk/compare/5e011153dca517d7f75ac530ab868f083f38880d...1790959de207a3d1b8ed624fbb3863eb0c0273d6). Empreintes identiques pour ble_server.c, link_pairing.c, la configuration Plus2 et son pilote de carte. L’octet 00 après FF FF concorde avec un appareil Wi-Fi non configuré sans mode BLE Gadget autonome. Le nom complet figure dans la réponse au scan. Aucun changement de ces champs n’a été tenté.

La préparation M2 et M4.4 sur deux copies du SDK 1790959 a réussi. Les tests simulés test_keys.py et test_recovery.py passent pour M4.4. Pas de compilation ESP32 ni de déploiement de cette nouvelle révision. Pour une intégration future, vérifier le [retour arrière après configuration interrompue](https://github.com/facebookincubator/muse-gadget-sdk/commit/666cd70d276e9d3d0933fc6b3f0976148e0cf0b4), les [appels simultanés en émission et réception](https://github.com/facebookincubator/muse-gadget-sdk/commit/8e5cc117f2132e8d81041e47249c882fbface90d) et [l’enregistrement sur la connexion vocale](https://github.com/facebookincubator/muse-gadget-sdk/commit/d23437d89bc91ede84981c18fda7e85f638ae3ff). Ces changements ne démontrent pas de correction de la détection iOS.

L’utilisateur confirme ensuite que nRF Connect affiche Connected et les services sur son iPhone. Cela confirme une découverte GATT par ce client. Dans la fenêtre USB de 100 s, deux marqueurs filtrés ont été observés à 62,1 s (annonce) et 82,1 s (connect failed status=1). Le filtre ne conservait alors pas la source. Ce message existe dans ble_server.c et ble_central.c. La tentative précise, son origine et sa cause restent indéterminées. Le moniteur distingue désormais link.ble de link.ble_central. L’association dans Muse reste à vérifier indépendamment.
