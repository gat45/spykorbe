# Essais du 17/12 au soir : la voix de Muse dans le casque

Carte : M5StickC Plus2 sur COM16. Casque : Shokz OpenRun Pro 2.
Image flashée en fin de séance : `images-claude/Muse-Plus2-M5-toutenun-M6-s22-a2dp.bin`
(sha256 9c612c19b7ace40f8201c501e004e08b52ac41210c1a158d2d47adacf421f18e).

Pour revenir à l'image d'avant (s20), dans `firmware/m5stick-plus2` :

```powershell
py -3.12 -m esptool --chip esp32 --port COM16 --baud 460800 write-flash 0x20000 images-claude\Muse-Plus2-M5-toutenun-M6-s20.bin
```

Seule la partition de l'application (0x20000) a été écrite. NVS, Wi-Fi et appairages ne sont pas touchés.

## 1. Ce qui a été essayé, dans l'ordre

| Image | Chemin de la voix | Durée de l'appel | Morceaux de voix joués | Entendu |
|---|---|---|---|---|
| s20 | canal d'appel du casque (SCO) | 64,4 s | 2 | rien |
| s20 | canal musique (A2DP), réglé à la main | 27,1 s (raccroché tôt) | 24 | – |
| s20 | canal musique (A2DP) | appel suivant | non mesuré | « un truc mais très coupé » |
| s21-radio | canal d'appel (SCO), remis au redémarrage | – | port USB perdu, pas de bilan | – |
| s22 | canal musique (A2DP), automatique | 34,7 s | 36 | – |
| s22 | canal musique (A2DP), automatique | 63,6 s | **402** | réponse complète côté Muse |

Toutes ces mesures viennent d'un seul appel chacune. Ce sont des ordres de grandeur.

## 2. Pourquoi rien ne sortait au début

- **Les notes n'ont pas de voix.** Muse répond aux notes en texte. Les « 10,56 s de réponse audio » du journal sont du silence qui sert à faire défiler le texte. Sur 1,4 million d'échantillons envoyés au casque, le niveau maximal était 0.
- **La commande `p` n'émet aucun son.** Elle ouvre seulement le canal musique. Mon premier essai « donne-moi du son » ne pouvait rien faire entendre.
- **Le canal d'appel du casque (SCO) coupe le Wi-Fi.** Il passe 20 à 26 Ko/s, alors qu'un appel en demande environ 130. Résultat : 2 morceaux de voix en 64 s.

## 3. Ce que corrige l'image s22

Le code est dans les sections 21 et 22 de `plus2_m6.py`.

**Section 21, la voix vers le casque :**
- **Réserve.** Le tampon entre Muse et le canal musique ne tenait que 100 ms. Le Bluetooth prend le son par paquets, et plus tard encore quand le Wi-Fi occupe la radio : chaque retard devenait un trou. La réserve passe à 500 ms, ce qui coûte 12,8 Ko de PSRAM.
- **Avance.** La lecture attend d'avoir 250 ms d'avance avant de commencer, et attend de nouveau après chaque manque.
- **Coupures comptées.** Le nombre de coupures s'affiche sur la ligne d'état `m` (`under=`).
- **Volume.** La voix perdait 12 dB avant d'aller au casque. Elle n'en perd plus que 6.
- **Test.** Vérifié sur PC avec un petit banc de test : attente de l'avance, reprise après un manque, comptage des coupures, réserve de 500 ms.

**Section 22, plus de canal d'appel :** dès que le casque se connecte, la carte ouvre le canal musique au lieu du canal d'appel. Le micro et le bouton du casque ne servent plus pour l'instant.

**Micro :** le gain du micro de la M5 est passé de 30 à 18 dB. C'est un réglage enregistré sur la carte (commande `mic_gain=18`), modifiable dans le menu.

## 4. Résultats de s22

- **Gain net.** 402 morceaux de voix joués en un appel, contre 2, puis 24 et 36. Muse a terminé sa réponse.
- **Encore des coupures.** Le casque a reçu 679 056 échantillons, soit 42 s de voix, et aucun n'a été rejeté. Mais la réserve s'est vidée **79 fois**, environ une coupure toutes les 0,5 s de voix. C'est mieux qu'avant, mais pas encore propre.
- **Le canal musique coûte aussi de la bande au Wi-Fi.** Pendant les notes, avec le canal musique ouvert, l'envoi tombe à **12–15 Ko/s**. C'est moins que les 20–26 Ko/s mesurés avec le canal d'appel ouvert. La carte envoie de la stéréo 44,1 kHz en continu, même pendant les silences.
- **Mémoire interne au plus bas.** Le minimum observé est de 9 Ko pendant l'appel. C'est très juste, avec un risque de plantage.
- **Le micro de la M5 n'enregistre rien.**
  - Toutes les prises du micro de la M5 sont à −100 dBFS, c'est-à-dire du silence numérique, avec un gain à 30 dB comme à 18 dB.
  - Muse ne t'entend donc probablement pas sur ce chemin. La baisse du gain ne peut pas être jugée tant que ce micro ne capte rien.
  - Le gain trop fort que tu entendais venait sans doute du micro du casque. En mode appel, il saturait presque (crête 29 205 sur 32 767), malgré la baisse de 12 dB déjà en place.
- **Muse ne confirme jamais la fin d'appel.** À chaque appel : « end-call: no answer ». La carte la termine à la connexion suivante.

## 5. Suite proposée, par ordre d'intérêt

1. **Faire marcher le micro de la M5.**
   - Le Plus2 a un micro numérique (PDM). Le journal indique que la carte enregistre un codec interne muet.
   - Sans ce micro, le chemin par le canal musique est sourd dans le sens toi → Muse.
   - L'alternative est de rouvrir le canal d'appel du casque seulement pendant que tu parles (l'alternat, §5.3 du rapport TAMPON).
2. **Fermer le canal musique quand Muse se tait.** L'ouvrir à l'arrivée de la voix et le suspendre 1 s après. Le Wi-Fi retrouve la radio pendant que tu parles.
3. **Alléger le canal musique.** Passer en mono avec un débit plus bas, puisque la voix de Muse est en mono 16 kHz côté carte. Moins de temps radio et moins de processeur.
4. **Une avance plus longue.** 500 ms d'avance avec 1 s de réserve, si les coupures restent nombreuses. Chaque coupure en moins coûte un peu de délai.
5. **Mémoire interne.** Regarder ce qui fait tomber le minimum à 9 Ko pendant un appel sur le canal musique.

## 6. Fichiers

- Code : `plus2_m6.py`, sections 20 à 22.
- Scripts de construction et de test, dans `resultats-2026-12-17/scripts/` :
  - `apply21.sh`, `apply22.sh` : construction ;
  - `t22.sh` : banc de test de l'avance ;
  - `mon2.py`, `hs.py` : journal et commandes par USB.
- Journaux masqués (MAC, IP, jetons) : `resultats-2026-12-17/logs/`.
- Images : `images-claude/`, avec une empreinte `.sha256` par image.
  - s19, s20 : versions précédentes ;
  - s21-radio : Wi-Fi sur le second cœur ;
  - s22-a2dp : flashée.
