# Appairage Muse sur M5StickC Plus2

## État du 15 décembre 2026

Le M5 démarre, charge le jeton local et restaure le prédicteur après redémarrage.
Le scan de démarrage a renvoyé zéro point d’accès. Deux connexions pendant
un essai iPhone se sont fermées après environ 300 ms, avec
`reason=531 mtu=23 notify=0`. Aucun événement de souscription, changement de
MTU ou écriture RX n’a été observé dans les traces filtrées de ces deux essais.
Le jeton n’a pas été validé côté serveur. Les deux problèmes, découverte
Wi-Fi et appairage, restent à isoler.

La [pile NimBLE de cette version](https://github.com/espressif/esp-nimble/blob/6330413d856dd5427c14a3570e09b2e114d38c53/nimble/host/src/ble_gap.c#L2358-L2442)
nettoie les abonnements GATT avant la notification de déconnexion.
Le [gestionnaire des abonnements](https://github.com/espressif/esp-nimble/blob/6330413d856dd5427c14a3570e09b2e114d38c53/nimble/host/src/ble_gatts.c#L1820-L1838)
peut donc ramener le compteur à zéro. Le seul champ final `notify=0` ne
permet pas de reconstituer la session. Le [décalage de 0x200](https://github.com/espressif/esp-nimble/blob/6330413d856dd5427c14a3570e09b2e114d38c53/nimble/host/include/host/ble_hs.h#L171-L174)
donne le code HCI [0x13](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-61/out/en/architecture%2C-change-history%2C-and-conventions/controller-error-codes.html),
une fermeture demandée par le pair. Le motif côté application reste inconnu.

## Variantes pour reproduire

Depuis la racine, dans un environnement ESP-IDF 6.0.3 activé, choisir une seule commande par compilation.

| Commande | Effet |
|---|---|
| `bash firmware/m5stick-plus2/build.sh` | Profil normal |
| `ORB_DIAGNOSTIC=trace bash firmware/m5stick-plus2/build.sh` | Suivi de la connexion BLE et durée de scan |
| `ORB_DIAGNOSTIC=scan bash firmware/m5stick-plus2/build.sh` | Même suivi et temps de scan actif de 30 à 180 ms pour les scans généraux |

Les deux variantes expérimentales ont été compilées et liées. Elles restent
à tester sur le matériel. Aucune ne modifie les règles d’authentification.
Les scans dirigés sur un réseau ou canal précis conservent leurs temporisations.
Pour le test, conserver le même iPhone et un point d’accès 2,4 GHz témoin.
Comparer plusieurs essais à distance et position constantes.

Sous Windows avec Python 3.12 et pyserial, fermer tout autre moniteur série puis
lancer `py -3.12 -B firmware/m5stick-plus2/monitor.py 90`. Le filtre n’écrit
aucun contenu de message et ne redémarre la carte qu’avec `--restart`.

- `sub_ever` mémorise l’activation des notifications au cours de toute la session.
- `cccd` et `restored` distinguent écriture de descripteur et restauration par la pile.
- `reads` et `writes` portent sur les caractéristiques Muse, pas sur tout le trafic GATT.
- `mtu_event` indique si la pile a signalé un changement. `interval` est exprimé en unités de 1,25 ms.
- `orb_wifi` indique la durée du scan et le nombre de points d’accès. Les valeurs 0/0 demandent les réglages par défaut du pilote.

## Sources comparées

Parmi les 772 forks publics parcourus sur GitHub, 770 contenaient le pilote
Plus2 au chemin attendu. Leur fichier correspondait à une version de
l’historique officiel. Les variantes intéressantes portent sur le
[suivi des abonnements](https://github.com/RongleCat/ai-passport-muse/blob/fee6234e08cd0f8c90fbe8af2a6bdfad5d2808a0/esp32/main/ble_server.c#L937-L952)
et la [fenêtre de scan Wi-Fi](https://github.com/huangxiankun/muse-gadget-sdk/blob/c52fc2642ddfdb363bf559d669b13819837766ad/esp32/main/wifi_mgr.c#L675-L686).
Le [ticket iPhone #101](https://github.com/facebookincubator/muse-gadget-sdk/issues/101)
décrit un échange de données déjà commencé. Il ne prouve pas une cause commune.
