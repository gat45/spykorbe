# Wi-Fi et canal audio du casque : que peut-on mettre en tampon ? (17/12/2026)

Carte M5StickC Plus2 + casque Shokz OpenRun Pro 2, version M6 (son uniquement par le casque).

- **Image flashée :** `images-claude/Muse-Plus2-M5-toutenun-M6-s20.bin`, sha256 `75da4ebdf333d5dc009f8482295fac11731779b1bcd930465d10a502e0c0b6cd` (sections 1 à 20 de `plus2_m6.py`). Le test de reconnexion passe et le démarrage a été vérifié : Muse connecté en 3,0 s, aucun plantage.
- **Retour arrière :** `-s19.bin` (sha256 `31f6051a…`) ou l'image M6 d'origine `Muse-Plus2-M5-toutenun-M6.bin` (`a23d2735…`), à écrire en 0x20000.
- **Image d'essai :** `-s21-radio.bin`, sha256 `6d5345ca6db3b9e3af5b9fd711a9f5b2b4cd522db93723162e3528bef130c2d5` (§5.2). Elle a été flashée 40 s pour vérifier son démarrage (Muse connecté en 2,9 s, 133 Ko de PSRAM libre, aucun plantage), puis la carte est repassée en s20, elle aussi revérifiée.

Sources : journaux série `m6nb`, `m6pace2`, `m6call2` et `pair2` ; code du SDK Muse 5e011153 ; documentation ESP-IDF 6.0.3 (`api-guides/coexist.rst`). On n'a qu'une poignée de notes et un seul appel avec le canal audio ouvert : les chiffres sont des ordres de grandeur.

## 1. Les débits en jeu

| Flux | Format sur le réseau (code du SDK) | Débit nécessaire |
|---|---|---|
| Note vocale | WAV 16 kHz, PCM 16 bits, encodé en base64 dans le JSON de `/chat/stream` | 42,7 Ko/s |
| Appel : micro vers Muse | PCM rééchantillonné à 24 kHz, base64, une ligne JSON `input_audio_buffer.append` toutes les 40 ms | environ 65 Ko/s |
| Appel : voix de Muse | PCM 24 kHz en base64 (`audio_delta`, débit vérifié égal à 24000) | environ 64 Ko/s quand elle parle |

**Débit Wi-Fi mesuré avec le canal audio ouvert :** 20 à 26 Ko/s.
- **Note 4 de `m6nb` :** environ 26 Ko/s pendant l'appui, environ 20 Ko/s après.
- **Note 2 de `m6pace2` :** environ 20 Ko/s. Ces anciennes images gardaient le canal ouvert après le relâchement.
- **Sans canal audio :** une note de 62 Ko a fini de partir 0,1 à 0,3 s après le relâchement. Le plafond réel n'est pas mesuré, mais il est bien plus haut.

**Conséquences :**
- **Note :** il manque environ 17 à 23 Ko/s. Le micro produit 32 Ko/s de son, il en part 15 à 20 Ko/s, donc le retard grossit d'environ 12 à 17 Ko/s pendant l'appui.
- **Appel en duplex intégral :** il faut environ 130 Ko/s et on en a 20 à 26, soit 5 à 6 fois trop peu.

## 2. Ce que montrent les journaux

- **Les notes perdaient la fin de la phrase :**
  - `m6nb` : 14 messages `mic backlog full, dropped audio`, soit 0,27 s perdues sur 4,76 s.
  - `m6pace2` : 45 messages, soit 0,86 s perdues sur 4,96 s (17 %).
  - Les pertes commencent 3,4 s (`m6pace2`) et 4,4 s (`m6nb`) après l'appui.
- **Pourquoi :** le SDK garde le micro en attente dans `IN_BYTES`, qui ne fait que 2 s (64 Ko) en mode compact. Ce mode est imposé pour les cartes à 2 Mo de PSRAM (`CONFIG_MUSE_HATCH_COMPACT_BUFFERS=y`).
- **Appel avec le canal ouvert (`m6call2`, 40 s) :**
  - Bilan affiché : `10 audio frames played`. La voix de Muse n'est presque jamais arrivée.
  - Rafale de `SCO xmit Q overflow` à 65,5 s.

## 3. Ce qu'un tampon peut régler, et ce qu'il ne peut pas

Un tampon absorbe un manque **passager**. Il lui faut un moment où le Wi-Fi va plus vite que le flux, pour se vider. Il ne comble pas un manque **permanent**.

- **Notes : oui.**
  - Le manque ne dure que pendant l'appui.
  - Au relâchement, la section 18 ferme le canal audio, le Wi-Fi retrouve sa pleine vitesse et vide le tampon.
  - Taille nécessaire : environ 15 Ko/s × durée de l'appui.
- **Appel en duplex intégral : non.**
  - Le manque dure tout l'appel, dans les deux sens.
  - Un tampon plus grand ne fait que retarder la perte de son, en ajoutant du délai.
- **Appel à l'alternat (« talkie-walkie ») : oui.** Le canal audio n'est ouvert que quand quelqu'un parle (§5.3).

## 4. Fait aujourd'hui : section 20 (flashée)

- **Tampon micro des notes : 2 s → 4 s** (128 Ko de PSRAM, soit 64 Ko de plus).
  - Les pertes ne commencent plus qu'après environ 7,7 s d'appui, contre 3,4 à 4,4 s avant (calcul avec un retard qui grossit de 16,7 Ko/s).
  - **Essayé d'abord avec 5 s :** cela coûtait 96 Ko et ne laissait que 99 Ko de PSRAM libre pendant la session. C'est trop juste : le SDK prévient qu'avec 2 Mo de PSRAM une conversation manque de mémoire avec des tampons larges, et une ligne d'événement peut grossir jusqu'à 256 Ko.
  - **PSRAM libre pendant la session :** 196 Ko en s19, 133 à 136 Ko en s20.
  - **Le tampon MP3 des réponses ne pouvait pas financer ce gain :** `plus2_call.py` ne l'alloue déjà qu'au moment d'une synthèse vocale, et le SDK n'en ouvre jamais.
- **Nouvelle ligne de journal**, chaque seconde pendant l'envoi d'une note :
  `note up: <octets> B in <ms> ms = <débit> KB/s, mic waiting <attente> KB`.
  Ce soir, elle donnera le vrai débit avec le canal ouvert, puis après le relâchement.
- **Limite :** une note de plus de 8 s au casque perd encore sa fin, environ 0,5 s par seconde supplémentaire au débit actuel. Muse coupe les notes à 15 s.

## 5. Pistes suivantes, par ordre d'intérêt

### 5.1 Notes : envoyer en 8 kHz (aucune mémoire en plus)

- **Le micro du casque est en CVSD 8 kHz** (la section 9 a désactivé le mSBC). `plus2_hfp` le rééchantillonne à 16 kHz, donc la moitié haute du signal à 16 kHz est vide.
- **Le gain :** un WAV à 8000 Hz divise le flux par deux, soit 21,3 Ko/s sur le réseau. C'est à peu près ce que le Wi-Fi donne avec le canal ouvert : le retard ne grossit plus, et des notes de 15 s passent sans perte.
- **L'en-tête porte la fréquence** (`muse_hatch_wav_header(note, MIC_RATE)`), mais on ne sait pas si le serveur Muse accepte du 8 kHz. Une note de test le dira avant de généraliser.
- **Travail :**
  - décimer par deux dans `record_note`, en moyennant les paires d'échantillons ;
  - écrire l'en-tête à 8000 ;
  - garder les seuils de 15 s et 0,3 s ;
  - environ 30 lignes.

### 5.2 Radio : appliquer la recommandation d'Espressif (image d'essai prête)

- **La documentation `coexist.rst` le dit :** sur ESP32, il faut placer la tâche Wi-Fi sur un autre cœur que le contrôleur et la pile Bluetooth.
- **Sur la M6, tout est sur le cœur 0 :** la tâche Wi-Fi, le contrôleur Bluetooth, Bluedroid, l'hôte NimBLE (priorité 21) et `muse_chat` (TLS, chiffrement Noise, base64).
- **Correction de mon rapport d'hier :** cette même page classe « Wi-Fi STA connecté + BR/EDR connecté » en **Y (supporté)**, pas en C1. Le classement C1 (« instable ») concerne le point d'accès et le renifleur.
- **Les tampons TCP sont petits,** mais on ne peut pas les agrandir :
  - 16 Ko en envoi, fenêtre de 16 Ko, MSS 1200 ;
  - si un aller-retour approche 0,7 s quand le canal est ouvert, 16 Ko par aller-retour donnent environ 23 Ko/s, exactement ce qu'on observe ; la limite pourrait donc venir de TCP plutôt que du temps d'antenne ;
  - j'ai essayé 32 Ko, mais le SDK Muse refuse de compiler (`cmake/validate_config.cmake`) : sur l'ESP32, il exige 16 384 octets pour garder de la RAM DMA. On respecte cette limite.
- **Image `-s21-radio` (démarrage vérifié, pas installée) :** s20, plus la tâche Wi-Fi sur le cœur 1, et rien d'autre. Seule la configuration change, le code est celui de s20.
- **Test A/B :** la même note sur s20 puis sur s21-radio, en comparant les lignes `note up`.

### 5.3 Appels : passer à l'alternat avec le casque

- **Principe :**
  - le canal audio n'est ouvert que pendant que tu parles ;
  - la réponse se télécharge canal fermé, à pleine vitesse ;
  - on rouvre le canal pour la jouer depuis le tampon.
- **Les tampons existent déjà en PSRAM** (alloués par le SDK au démarrage), donc pas de mémoire en plus :
  - 6 s de micro tenu (`CALL_IN_BYTES`) ;
  - 4 s de réponse (`CALL_OUT_BYTES`) ;
  - 5 s de réponse en attente du relâchement (`DEFER_SAMPLES`).
  - Le SDK a déjà un mode d'appel à l'alternat (`v_ptt`) : il n'envoie que le son tenu et met la réponse en attente jusqu'au relâchement.
- **Calcul :**
  - on part avec 9 s de réponse en tampon avant de rouvrir le canal ;
  - pendant la lecture, le téléchargement continue à environ 0,3 fois le temps réel (20 Ko/s sur 64 nécessaires) ;
  - les réponses jusqu'à environ 13 s passent sans trou, les plus longues font une pause.
- **Le prix :**
  - 0,1 à 1 s par ouverture du canal (0,9 s si le lien s'est mis en veille) ;
  - l'attente que la réponse soit en tampon ;
  - on ne peut plus couper la parole à Muse.
- **Variante :** jouer la réponse en A2DP. A2DP ne réserve pas de créneaux radio, et le chemin existe déjà (sections 14 et 16, retirées pour les notes). Il coûte un changement de profil sur le casque (environ 1 s) et reste à tester.
- **Pas encore codé :** à décider après les mesures de ce soir.

### 5.4 Ce qui ne marchera pas

- **Agrandir le tampon micro de l'appel mains-libres** (`HANDS_FREE_IN_BYTES`, 2 s) : le manque est permanent, cela ajoute seulement du délai.
- **Baisser le débit d'un appel :** le serveur impose du PCM 16 bits à 24 kHz dans les deux sens. Le format de la voix de Muse est vérifié, celui du micro est fixé par le protocole. L'appareil n'a pas le choix du codec.
- **Le mSBC 16 kHz :** la section 9 a mesuré des pertes massives quand il passe par HCI avec le Wi-Fi actif (1 245 448 octets perdus sur 1 350 392 envoyés).
- **`esp_coex_preference_set` :** fonction dépréciée, sans effet documenté sur le canal audio.
- **Des tampons TCP plus grands :** bloqués par le SDK sur l'ESP32 (§5.2).

## 6. À ajouter au test de ce soir

À faire après le protocole du §5 de `RAPPORT-LATENCES-2026-12-17.md` :

1. **Une note longue au casque, d'environ 10 s :**
   - compter les `mic backlog full`, on n'en attend aucun avant environ 8 s ;
   - relever les lignes `note up` (débit pendant l'appui et après le relâchement).
2. **Si on a le temps :** je flashe `-s21-radio` par USB (environ 1 min) et on refait la même note pour comparer les débits.

Retour à s20 après l'essai :

```powershell
py -3.12 -m esptool --chip esp32 --port COM16 --baud 460800 write-flash 0x20000 images-claude\Muse-Plus2-M5-toutenun-M6-s20.bin
```
