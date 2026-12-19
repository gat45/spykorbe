# Muse SDK : issues et forks utiles pour la Waveshare S3 1.8 (18/12/2026)

Dépôt : facebookincubator/muse-gadget-sdk (808 forks, 137 issues ouvertes, 3305 étoiles). 129 issues lues par titre (gh issue list, 200 max), 7 lues en détail.

## Son, appui court, appels vocaux
| Issue | État | Ce qu'elle dit | Pour nous |
|---|---|---|---|
| [#243](https://github.com/facebookincubator/muse-gadget-sdk/issues/243) | fermée (doublon) | Sur 1.75C, réponses « silencieuses » : le firmware demande du texte et joue du silence pour rythmer les sous-titres. | C'est notre « pas de son » : normal sans appels vocaux. |
| [#14](https://github.com/facebookincubator/muse-gadget-sdk/issues/14) | fermée | Réponses parlées = `CONFIG_MUSE_REALTIME_VOICE` (#275). | Activé dans le build en cours. |
| [#542](https://github.com/facebookincubator/muse-gadget-sdk/issues/542) | fermée | Appel BLE sans audio sur 1.75C : cause = réglage app « Sous-titres pendant les appels » sur **Toujours**. Le mettre sur **Quand muet**. | À régler dans l'app. |
| [#405](https://github.com/facebookincubator/muse-gadget-sdk/issues/405) | ouverte | Appels 1.75C : `backend_unavailable` intermittent, côté service. | Possible, hors de notre portée. |
| [#508](https://github.com/facebookincubator/muse-gadget-sdk/issues/508), [#512](https://github.com/facebookincubator/muse-gadget-sdk/issues/512), [#344](https://github.com/facebookincubator/muse-gadget-sdk/issues/344) | ouvertes | Appels : audio descendant à zéro, parole non transcrite, parole supprimée. | Bugs connus du mode expérimental. |
| [#610](https://github.com/facebookincubator/muse-gadget-sdk/issues/610), [#636](https://github.com/facebookincubator/muse-gadget-sdk/issues/636) | ouvertes | Réponse vocale muette ou hachée par le relais BLE du téléphone. | Si le Wi-Fi tombe, l'audio passe par le téléphone. |

## Avatar Muse
| Issue | État | Pour nous |
|---|---|---|
| [#514](https://github.com/facebookincubator/muse-gadget-sdk/issues/514) | ouverte | Avatar refusé au-delà de 512 Kio ; sur 1.75C (8 Mo PSRAM) un avatar 1600×1600 échoue aussi faute de marge PSRAM. Notre PSRAM libre ≈ 4,4 Mo : même risque. |
| [#622](https://github.com/facebookincubator/muse-gadget-sdk/issues/622) | ouverte | L'avatar échoue sans aucun journal si l'allocation est refusée. |
| [#719](https://github.com/facebookincubator/muse-gadget-sdk/issues/719), [#718](https://github.com/facebookincubator/muse-gadget-sdk/issues/718) | ouvertes | Demandes : avatar synchronisé hors appels, vidéo d'avatar sur fond noir. |

## RAM interne, jeton, divers
- [#351](https://github.com/facebookincubator/muse-gadget-sdk/issues/351) (fermée) : « Can't reach Muse's server » quand la RAM interne fragmentée ne loge pas la pile de 8 Kio de la tâche VM. Corrigé sur main (#397, #364, #415, #440 libèrent la RAM interne des S3). À vérifier sur 5e011153 : notre plus grand bloc interne est 14 Kio, 5 Kio au pire.
- [#129](https://github.com/facebookincubator/muse-gadget-sdk/issues/129), [#151](https://github.com/facebookincubator/muse-gadget-sdk/issues/151) : jetons neufs refusés (401), jeton périmé dans la session vocale.
- [#556](https://github.com/facebookincubator/muse-gadget-sdk/issues/556) (fermée) : l'outil web envoie le jeton au mauvais port sur les ponts USB doubles : cohérent avec notre échec par la console.
- [#866](https://github.com/facebookincubator/muse-gadget-sdk/issues/866) : chat en BLE seul via iPhone verrouillé (1.75C).
- [#438](https://github.com/facebookincubator/muse-gadget-sdk/issues/438) : Home Link local ne persiste pas (nom d'hôte exigé, proxy par IP).

## Forks utiles
| Fork | Intérêt |
|---|---|
| [jonsteinberg/muse-gadget-with-voice](https://github.com/jonsteinberg/muse-gadget-with-voice) | Réponses parlées par TTS (ElevenLabs) via `start_tts` : modèle pour un TTS local (Piper sur le PC). |
| [sasa-mkwy/muse-gadget-okaeri](https://github.com/sasa-mkwy/muse-gadget-okaeri) | Réponses parlées et salutation, CoreS3 SE. |
| [kscng/muse-gadget-sdk](https://github.com/kscng/muse-gadget-sdk) | StackChan : réponses parlées, STT ElevenLabs. |
| [MarquesHao/muse-gadget-sdk](https://github.com/MarquesHao/muse-gadget-sdk) | Waveshare 1.75C (cousine de la 1.8) : trois modes + animal « Jolly ». |
| [jksim/muse-gadget-sdk-selfhost](https://github.com/jksim/muse-gadget-sdk-selfhost) | Serveur Muse local (Whisper, Piper, LLM compatible OpenAI) : voie LLM local. |
| [Amal97/muse-gadget-sdk](https://github.com/Amal97/muse-gadget-sdk) | Mode OpenAI direct (Waveshare 1.75) : 524 commits de retard, 33 conflits sur 5e011153. |
| [Seeed-Projects/seeedstudio-muse-gadget-sdk](https://github.com/Seeed-Projects/seeedstudio-muse-gadget-sdk), [Liu-zhongxian/muse-esp32-s3-lichuang](https://github.com/Liu-zhongxian/muse-esp32-s3-lichuang) | Portages constructeur / carte S3. |

Limites : forks triés par étoiles et filtrés sur « poussé après création » (les 40 premiers) ; contenu des forks non audité ; issues lues par titre sauf #14, #243, #351, #405, #514, #542, #610.
