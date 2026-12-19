# M5StickC Plus2 · images ESP32 8 Mo

**[M4.4](Muse-Plus2-M4.4.bin)** est l’image installée et relue après écriture lors de cet essai. I a été vérifiée sur le même appareil avant L. H, J et K ont été compilées hors carte. Chaque fichier contient l’application signée issue du build, sans partition NVS, jeton utilisateur, bootloader ni table de partitions. Ce ne sont pas des sauvegardes complètes. Ne pas écrire à l’adresse zéro. Le banc utilisait une partition applicative à 0x20000. Vérifier la table et le slot actif avant toute utilisation. Ne convient pas au S3.

| Image | Variante | Commit source |
|---|---|---|
| A | Muse sans Orbe | ed4c138 |
| B | Orbe, 8 tampons TX | b75c1db |
| C | Diagnostic BLE et scan | c0f179b |
| D | Diagnostic sans interface Muse | bf26d9b |
| E | Protection du scan | 934cb60 |
| F | Audio compact | 8e3955a |
| G | Buzzer avec compression | bb0be8f |
| H | DSP du SDK, essai hors carte | 74a502f |
| I | DSP et tampons en PSRAM | voir plus2_ram.py |
| J | Autotest MP3 compact | voir prepare.sh |
| K | Appel vocal Muse par Wi-Fi | voir prepare.sh |
| L | Appel et prévisions des ressources de Muse | voir prepare.sh |
| M1 | Tampon natif de 32 Kio | 215ba36 |
| M2 | Activité neuronale indépendante de LVGL | 3faefb4 |
| M3-BT | Muse Wi-Fi et écouteurs A2DP, sans configuration BLE | voir plus2_headset.py |
| M4-HFP | Passerelle mains libres expérimentale, sans configuration BLE | voir plus2_mic.py |
| M4.1 | Liste des casques mémorisés, validation des poids avant sauvegarde | voir plus2_reconnect.py |
| M4.2 | Buzzer au repos en appel HFP et mesure du signal sortant | Test sur hôte, hors carte |
| M4.3 | Diagnostic HFP et liste des appels | Installée et relue sur Plus2 |
| M4.4 | Maintien du mode casque après coupure et scan sans nom | Installée et relue sur Plus2 |

Vérification locale avec `sha256sum -c SHA256SUMS`. Les signatures RSA-PSS ont été vérifiées avec les clés publiques embarquées, ce qui vérifie la cohérence des fichiers sans certifier l’identité du signataire. Les empreintes identifient les builds archivés. Une recompilation peut produire des octets différents.

[Tests](../TESTS.md) · [Construction](../compare.sh) · [SDK Muse et licences des dépendances](https://github.com/facebookincubator/muse-gadget-sdk/tree/5e011153dca517d7f75ac530ab868f083f38880d) · [Licence Muse](LICENSE-Muse.txt)

Les variantes B, C, E, F, G, H, I, J, K et L adaptent le SDK avec les sources Orbe. D remplace le démarrage par le diagnostic radio.
