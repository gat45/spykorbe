# Forks Muse : casque via le téléphone et mode API locale (18/12/2026)

Le dépôt de départ est facebookincubator/muse-gadget-sdk, qui compte 806 forks. 311 de ces forks ont été modifiés après leur création. Je les compare un par un au dépôt d'origine ; le balayage est en cours.

## 1. Ce que le SDK prévoit déjà (copie locale 5e011153)

- **Serveurs personnalisés :** l'option `CONFIG_HOMEHUB_CUSTOM_SERVER_HOSTS` (`esp32/main/Kconfig.projbuild:118`) accepte n'importe quel `api_url`, `api_url_v2` ou `noise_host`. Elle est réservée au développement : un build de release qui l'active ne compile pas. Mais le serveur visé doit **parler le protocole Muse** (poignée de main Noise, puis l'API de chat et de voix). Aucun serveur de ce type n'existe dans le SDK ni dans les forks vus.
- **Voix en direct :** `MUSE_REALTIME_VOICE` passe par la session voix de la VM Muse, avec `app_id` fixé à « hatch-web ».
- **Pas de lecture sur le téléphone :** aucune option ne fait jouer les réponses de Muse par le téléphone. Le `ROUTE_HFP` / `ROUTE_MUSIC` de `plus2_hfp.h` vient de nos propres patchs, pas du SDK.

## 2. Forks et projets utiles

| Projet | Ce qu'il apporte | Utilité pour nous |
|---|---|---|
| [adlternative/esp32-qoduck](https://github.com/adlternative/esp32-qoduck) (Apache-2.0, commit 5c17fd9ef7) | Retire le lien vers les serveurs Muse (`hatch.metaaivm.com`). Le remplace par un **WebSocket voix direct** : 16 kHz en montée, 24 kHz en retour. Le Wi-Fi et le jeton passent par BLE. | Le meilleur modèle pour un **mode local** : on pointe ce WebSocket vers un PC du réseau local au lieu d'un cloud. |
| [HUKA-CHAN/muse-gadget-sdk, branche `local-tts-speak`](https://github.com/HUKA-CHAN/muse-gadget-sdk/tree/local-tts-speak) | Ajoute `MUSE_LOCAL_TTS_URL`, une URL de secours et un jeton `X-Tts-Auth` : le texte de la réponse est envoyé en POST, un MP3 revient. Contrôles TLS et pas de redirections. | Montre comment brancher un **service du réseau local** dans `muse_chat_session.cpp`. Muse reste le LLM. |
| [kirimomi/muse-gadget-sdk](https://github.com/kirimomi/muse-gadget-sdk) | Lecture des réponses à voix haute avec Gemini TTS, phrase par phrase. | Montre comment découper la réponse en phrases. |
| [compusam/muse-gadget-sdk](https://github.com/compusam/muse-gadget-sdk) | Lecture des réponses avec Cartesia TTS, en flux. | Même idée, avec un service en ligne. |
| [paolodelucia/muse-gadget-sdk](https://github.com/paolodelucia/muse-gadget-sdk) | « speak replies through our TTS relay » : la voix passe par un relais TTS. | Même idée, avec un relais. |
| [shuntaka9576/muse-realtime-bridge](https://github.com/shuntaka9576/muse-realtime-bridge) | Un serveur sur la VM Muse relaie la voix vers OpenAI Realtime, avec un mode écho pour tester. | Garde Muse, mais remplace le cerveau côté VM. Ce n'est pas local au sens du réseau local. |
| [wli12/…-for-pebble-ring](https://github.com/wli12/muse-gadget-sdk-for-pebble-ring) | Un pont qui transcrit la voix et renvoie de l'audio. | Montre l'architecture d'un pont. |
| [vshalpnjabi](https://github.com/vshalpnjabi/muse-gadget-sdk) et [jsdsochill](https://github.com/jsdsochill/muse-gadget-sdk) | Appels mains libres avec « Hey Muse ». | Utile pour l'ergonomie. |

Sur GitHub, je n'ai trouvé **aucun fork** qui combine le serveur BLE de Muse avec A2DP/HFP sur un ESP32 classique. Je n'en ai trouvé **aucun** non plus qui envoie l'audio de la carte vers le téléphone. Sur ces deux points, notre Plus2 reste seule.

### Balayage terminé : les trouvailles décisives

98 des 311 forks actifs ont leurs propres commits.

| Projet | Ce qu'il apporte |
|---|---|
| **[jksim/muse-gadget-sdk-selfhost](https://github.com/jksim/muse-gadget-sdk-selfhost)** (branche `self-host`, Apache-2.0, poussée le 28/11) | **`musehost`, un Muse auto-hébergé sur le réseau local.** Il gère l'enrôlement, les jetons, le lien Noise et le chat. Côté voix : Whisper pour la transcription, Piper pour la synthèse vocale. Côté cerveau : Claude, OpenAI, **un vLLM local** ou un agent Hermes. Le firmware fait confiance à l'autorité de certification (CA) de l'hôte et épingle sa clé Noise, deux éléments reçus à l'appairage (`provision_v2`). **C'est exactement le « mode API locale »**, protocole Muse compris. Il a été conçu pour un Raspberry Pi 5 et testé sur CoreS3 (ESP32-S3) seulement. Son `install.sh` s'installe par `curl \| sudo bash` : ne pas le lancer tel quel. |
| [rooma1989/muse-gadget-sdk](https://github.com/rooma1989/muse-gadget-sdk) | Push-to-talk et lecture des réponses par **notre propre serveur de parole**, sur des cartes **sans PSRAM**. Il ajoute aussi un composant `relay_route` (un relais TCP à soi). |
| [himomohi/muse-gadget-sdk](https://github.com/himomohi/muse-gadget-sdk) | **Un relais BLE L2CAP passant par l'iPhone** (`ble_relay.c`, app iOS « MuseBLEBridge ») quand il n'y a pas de Wi-Fi. Il ne transporte que du réseau chiffré, **pas l'audio**. |
| [everettjf/crab-stick](https://github.com/everettjf/crab-stick) | Un compagnon StickS3 autonome qui passe par un pont sur Raspberry Pi. |
| [Amal97](https://github.com/Amal97/muse-gadget-sdk) et [rongxike](https://github.com/rongxike/muse-gadget-sdk) | Un mode voix OpenAI autonome pour le premier ; un backend de chat RouteLLM pour le second. |

**Conséquence :** l'option L1 de la section 4 reste la plus simple, mais **L2 n'est plus à écarter**. musehost implémente déjà le côté serveur, et son serveur LLM « vLLM » est compatible OpenAI : on peut donc le pointer vers llama.cpp ou Ollama (à vérifier). Pour l'adapter à notre Plus2, il faudrait :
- porter les patchs firmware de jksim (confiance dans le CA, épinglage Noise) dans s27 ;
- faire tourner musehost sur un PC ou dans WSL plutôt que sur un Pi (non vérifié) ;
- vérifier la RAM interne de l'ESP32 classique avec TLS vers l'hôte.

## 3. Casque Bluetooth via le téléphone

| Option | Principe | Coût | Avis |
|---|---|---|---|
| **A. Multipoint Shokz** | L'OpenRun Pro 2 se connecte au téléphone ET à la M5 en même temps, mais ne joue qu'une source à la fois et bascule de l'une à l'autre ([FAQ Shokz](https://uk.shokz.com/pages/openrun-pro-faq), [manuel Pro 2](https://cdn.shopify.com/s/files/1/0074/1890/4612/files/OpenRun_Pro_2_Online_User_Manual.pdf)). | Aucun code. | À tester en premier : appels et musique du téléphone, plus Muse depuis la M5. |
| **B. La réponse jouée par le téléphone** | La M5 n'utilise plus A2DP. Le pont local (§4) sert une page web ; l'iPhone l'ouvre dans Safari, et la réponse y est jouée puis routée par iOS vers les Shokz. | Il faut un pont sur PC et une page ouverte sur le téléphone. | **Libère la RAM interne** prise par A2DP et Bluedroid, notre point faible. |
| C. Audio en BLE vers l'iPhone | Il faudrait une app iOS à nous. Safari sur iOS n'a pas Web Bluetooth, et l'app Muse appartient à Meta. | Lourd. | À écarter. |

## 4. Mode API locale pour un LLM local

**Mon conseil (option L1) :** un « pont local », hors des serveurs Muse.

```
M5 (micro, 16 kHz PCM) --Wi-Fi HTTP/WS--> PC du réseau local (pont)
   whisper.cpp (transcription) -> llama.cpp / Ollama (/v1/chat/completions) -> Piper (synthèse vocale)
<-- texte (légende) + PCM 16 kHz -- headset_write() -> Shokz   (ou page web -> iPhone -> Shokz, option B)
```

- **Côté M5 :** un nouveau mode, « Local ». Le bouton enregistre une note, l'envoie en POST et lit la réponse en flux. On réutilise le chemin `headset_write` / `muse_state_set_hint` déjà en place, sur le modèle du lien WebSocket de qoduck. On ajoute aussi un réglage `LOCAL_API_URL` et un jeton par build, dans le style de `MUSE_LOCAL_TTS_*`.
- **Côté PC :** un petit serveur. Une seule route, `POST /talk` : un WAV en entrée, une réponse NDJSON en sortie, avec le texte et des morceaux de PCM. Il expose aussi `/healthz` et une page `/ecoute` pour l'option B.
- **Muse reste utilisable :** le mode local coupe seulement la session Muse.

**Option L2, à écarter pour l'instant :** activer `HOMEHUB_CUSTOM_SERVER_HOSTS` et écrire un faux serveur Muse. Il faudrait réimplémenter Noise et toute l'API Muse, sans documentation publique.

## Points non vérifiés

- Le balayage est terminé : 98 des 311 forks actifs ont leurs propres commits. Je les ai triés par leurs messages de commit ; je n'ai pas lu leur code.
- Rien n'a été testé sur la carte.
- Le comportement du multipoint quand la M5 joue en A2DP pendant un appel sur l'iPhone n'est pas vérifié.
- La latence du pont n'est pas mesurée. Qoduck annonce 1 à 2,5 s avec un service en ligne.
