# Plan de contingence — M5StickC Plus2 / Muse tout-en-un (18/12/2026)

Le constat a été fait en lecture seule : rien n'a été modifié, flashé ni commité.

## État de départ

- **Sur la M5 :** « Orbe qui parle » seule, sans Muse (`97e221a8`). Muse ne tourne pas en ce moment. Cette version n'écrit ni en NVS ni en flash : le Wi-Fi, le jeton et l'appairage Shokz laissés par s25 sont intacts.
- **Image Muse validée sur la carte :** s25 `cddfa3a3`.
- **Images construites mais jamais testées sur la carte :** s25b `07cf11db` et s26 `f06d9cb5`.
- **Empreintes :** les 13 images de `images-claude/` correspondent à leur `.sha256`.
- **Partitions (8 Mo) :**

  | Partition | Adresse |
  |---|---|
  | nvs | 0x11000 |
  | otadata | 0x1D000 |
  | ota_0 | 0x20000 |
  | ota_1 | 0x400000 |
  | prod_data / prod_bak | 0x7E0000 |

## Risques classés

| # | Risque | Gravité | Probabilité | Parade |
|---|---|---|---|---|
| R1 | `H:\memllm\M5-…-20261215\before.bin` et `…\avant-M5-20261216-*.bin` ne sont **pas ignorés** par git à la racine `H:\memllm`. Pareil pour `backups/`. Or le dépôt gat45/memellm est **public**. Un `git add -A` à la racine les publierait, avec NVS, Wi-Fi, jeton et prod_data. | Critique | Moyenne | Ajouter `*.bin`, `backups/` et `M5-Muse-*/` à `.git/info/exclude` : c'est local et jamais poussé. Vérifier ensuite avec `git status`. |
| R2 | Tout le travail s25, s25b et s26 n'est **pas commité** : sections 25 et 26 de `plus2_m6.py`, `orb_talk.h`, `orbe_voice.h`, runtime ORBE V2, images s25 et suivantes. Il n'existe qu'en une seule copie, sur H:. | Haute | Faible | Faire un commit local (sans push), ou une copie `.zip` hors de H:. |
| R3 | La dernière sauvegarde flash complète date du **16/12 à 19h06**. L'appairage Shokz et les réglages du 17/12 ne sont dans aucune sauvegarde. | Moyenne | Faible | Avant le flash s26 : lecture seule de la NVS (`read-flash 0x11000 0xC000`) vers un fichier privé. |
| R4 | **otadata / ota_1.** On flashe toujours ota_0 à 0x20000. Si une mise à jour OTA (HOMEHUB_OTA est activé) écrit ota_1 et le marque actif, nos flashs à 0x20000 seront **ignorés en silence** et l'ancienne image continuera de démarrer. | Moyenne | Faible | Après chaque flash, vérifier dans le journal série que c'est la bonne image qui démarre (ligne `orbe-talk` ou numéro de version). Si ce n'est pas le cas, effacer seulement otadata (0x1D000, 8 Ko), et seulement avec ton accord. |
| R5 | Le build dépend de **trois choses non versionnées** : le SDK Muse (`enquetes/20261215-202510-muse/state/ble-sdk.tar.gz`, non suivi par git), l'ESP-IDF 6.0.3 dans la distribution WSL (`/home/videl/spykorbe-s3/idf`) et l'espace `/dev/shm/aio.ryVa8x`, qui disparaît au redémarrage de WSL. | Moyenne | Moyenne | Le tarball et les scripts `full26base.sh` / `apply26.sh` suffisent à reconstruire en environ 10 min. Garder une copie du tarball ailleurs que sur H:. |
| R6 | s26 inclut **s25b, qui n'a jamais tourné sur la carte**. Si elle plante, impossible de savoir si la cause est la forecast v2 (section 25) ou la parole (section 26). | Moyenne | Moyenne | Flasher s26. En cas de souci, flasher s25b seule pour isoler la cause, puis revenir à s25. |
| R7 | Le calcul d'ORBE V2 en PSRAM est plus lent. La tâche « orbe » a la priorité 1 et une pile de 4 Ko. Un débordement de pile, ou une famine du watchdog, causerait un redémarrage en boucle. | Moyenne | Faible | Le journal série dira `Guru Meditation`, `stack overflow` ou `task_wdt`. Dans ce cas, reflasher s25. |
| R8 | **Coupure d'alimentation de la Plus2.** Sur batterie, un plantage très tôt au démarrage, avant le maintien du GPIO4, éteint la carte. | Faible | Faible | Flasher et tester branché en USB. La ROM de téléchargement de l'ESP32 reste toujours accessible par le CH9102 : la carte ne peut pas être « briquée » tant qu'on n'écrit ni le bootloader ni la table de partitions. |
| R9 | **Mauvais port.** Flasher par erreur COM4 (CH343) au lieu de COM16 (CH9102, série 575C029966). | Haute | Faible | Revérifier l'ID USB juste avant chaque flash. Cette vérification est déjà en place. |
| R10 | Le babil de l'Orbe gêne Muse : il réveille A2DP, ou se superpose au début d'une réponse. | Faible | Moyenne | Le code coupe déjà le babil dès que Muse n'est plus au repos. À vérifier avec un appel test. Sinon, désactiver la section 26 et garder s25b. |

## Procédures de repli

1. **s26 ne démarre pas ou redémarre en boucle**
   - Flasher s25 à 0x20000 (seule l'application est écrite) :
     `py -3.12 -m esptool --chip esp32 --port COM16 --baud 460800 write-flash 0x20000 Muse-Plus2-M5-toutenun-M6-s25-micbuzzer.bin`
   - La NVS n'est pas touchée : Wi-Fi, jeton et appairages restent.
2. **La NVS est corrompue (Muse ne retrouve plus son Wi-Fi ou son jeton)**
   - Restaurer seulement la plage NVS (0x11000, 0xC000) depuis la lecture faite à l'étape R3. À défaut, la prendre dans `avant-M5-20261216-*.bin`, mais sans l'appairage Shokz.
   - **Uniquement avec ton accord explicite.**
3. **Retour à l'état d'usine Muse d'origine**
   - Utiliser `backups/M5Stick-20261215-COM16/original.bin` (8 Mo).
   - C'est le dernier recours : on perd tout ce qui a été fait après le 15/12.
   - **Uniquement avec ton accord explicite.**
4. **Perte de l'espace WSL**
   - Lancer `full26base.sh`, puis `apply26.sh`, depuis `H:\memllm\.wsl-tmp\`.
5. **Perte du disque H:**
   - Il ne reste que ce qui est poussé sur GitHub : jusqu'à s24 (`e13f9e2`).
   - Tout ce qui va de s25 à s26 serait perdu (voir R2).

## Ce qui n'est pas couvert

- Aucune sauvegarde de la NVS postérieure au 16/12.
- Aucune vérification qu'un `.bin` d'application ne contient aucune chaîne secrète. Seul le sdkconfig a été contrôlé. Le jeton est en NVS, pas dans l'application, mais cela n'a pas été vérifié octet par octet.
- La couverture du test d'appel avec Muse (park/resume A2DP, `under`) reste nulle.
