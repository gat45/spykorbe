# Comparaison des LLM embarques pour ORBE (SNN + langage)

Date : 17 decembre 2026

## 1. Candidats

| Modele | Params | Quant | Taille | Vitesse | Cible | Specialite | Langue |
|---|---:|---|---:|---:|---|---|---|
| **PFor-180M** | 181 M | W1.58A8 | 44 Mo (SD) | 9 tok/s | ESP32-P4 | Chat + agent (tool use) | EN |
| **Needle 2** | 45 M | CQ2 (2-bit) | 14 Mo | 1,87 tok/s | ESP32-S3 | Tool calling, JSON garanti | EN |
| **TinyLM PLE** | 28,9 M (559 K dense + 25 M PLE) | INT8/INT4 | ~14 Mo | 9,5 tok/s | ESP32-S3 | Generation de texte | EN |
| **Transformer propre** | 328 k | Q8 | 340 Ko | a mesurer | tout | Draft / fallback | FR (TinyStories) |
| **GRU** | 42 k | Q8 | 42 Ko | a mesurer | tout | Mode ultra-bas | FR |
| **TinyTalk 2** | 8 M | Q4 | 4,5 Mo | 5 tok/s | ESP32-S3 | Chat EN simple | EN |

## 2. Forces et faiblesses

### PFor-180M
- **Forces** : vrai LLM (chat + agent), 9 tok/s, 181 M params, contexte 1024, MoE+PLE, accélération XespV (30x).
- **Faiblesses** : instable (12B tokens), anglais uniquement, 44 Mo sur SD card, entraînement non reproductible, latence ~111 ms/token (~3,5 s pour 32 tokens).
- **Rôle dans ORBE** : modèle principal si les ressources le permettent.

### Needle 2
- **Forces** : tool calling garanti (JSON valide), 45 M, 14 Mo, tourne sur ESP32-S3.
- **Faiblesses** : 1,87 tok/s (lent), spécialisé outils (pas de chat libre), pas de contexte long.
- **Rôle dans ORBE** : spécialiste outils (contrôle device, extraction structurée).

### TinyLM PLE
- **Forces** : 9,5 tok/s, 559 K dense (rapide), 25 M PLE en flash (XIP), text generation.
- **Faiblesses** : capacité limitée, pas d'agent, anglais, contexte 256.
- **Rôle dans ORBE** : génération de texte rapide, fallback si PFor indisponible.

### Transformer propre (328 k)
- **Forces** : tiny (340 Ko), français (TinyStories), export C bit-exact, draft pour speculative decoding.
- **Faiblesses** : incohérent au-delà de quelques mots, pas de raisonnement.
- **Rôle dans ORBE** : draft model pour speculative decoding, mode ultra-bas.

## 3. Architecture hybride recommandée (meilleur des mondes)

```
Observation Muse (10 Hz)
        |
   SNN (200 cellules) -> 11 taux + anticipation
        |
   World model -> phase + demande 5 ressources
        |
   Garde deterministe (heap, DMA, PSRAM, SD card, deadlines)
        |
   +-- si repos profond + blocs faibles -> GRU (42 Ko, 2.29 b/o)
   +-- si repos + blocs moyens -> Transformer propre (340 Ko)  [draft]
   +-- si repos + blocs suffisants -> TinyLM PLE (14 Mo)        [fast text]
   +-- si repos + blocs + SD card -> PFor-180M (44 Mo)          [chat+agent]
   +-- si outil necessaire -> Needle 2 (14 Mo)                   [tool calling]
        |
   Speculative decoding : draft (Transformer) propose K tokens,
   verify (PFor ou TinyLM) valide en batch
        |
   JEPA critique -> score de coherence
        |
   Sortie courte + journal (regret)
```

## 4. Choix par ressource disponible

| PSRAM disponible | Modèle actif | Vitesse | Capacité |
|---:|---|---:|---|
| < 100 Ko | GRU (42 Ko) | a mesurer | Intentions simples |
| 100–500 Ko | Transformer (340 Ko) | a mesurer | Brouillon rapide |
| 500 Ko–4 Mo | TinyLM PLE (14 Mo) | 9,5 tok/s | Texte court |
| 4–8 Mo | Needle 2 (14 Mo) | 1,87 tok/s | Outils / JSON |
| 8–32 Mo + SD | PFor-180M (44 Mo) | 9 tok/s | Chat + agent |

## 5. Speculative decoding (draft + verify)

- **Draft** : Transformer propre (328 k, rapide) propose 4–8 tokens.
- **Verify** : PFor ou TinyLM évalue les K tokens en un forward batch.
- **Acceptation** : tokens acceptés tant que la distribution matche.
- **Gain** : vitesse ~2–3× si le draft est bon (top-1 > 20 %).
- **Condition** : désactiver si le draft est trop faible.

## 6. Coexistence SNN + LLM (contraintes)

- **PFor** utilise ~44 Mo (SD) + ~1 Mo PSRAM + DIRAM pour cache.
- **SNN** : 7,3 Ko PSRAM + 6 000 o états.
- **World model** : 2,2 Ko PSRAM.
- **Écran MIPI** : buffers LVGL (~200 Ko).
- **Audio** : buffers I2S (~96 Ko).
- **Total actif** : ~44 Mo (SD) + ~1,5 Mo PSRAM + ~300 Ko (écran/audio).
- **Marge** : 32 Mo PSRAM − 1,5 Mo = ~30,5 Mo libre.

## 7. Plan d'intégration

1. **PC** : QAT INT4 sur le Transformer ; export C ; distillation PFor → petit modèle (si possible).
2. **PC** : implémenter speculative decoding (draft+verify) en NumPy ; mesurer.
3. **PC** : JEPA critique (encodeur EMA) sur le Transformer.
4. **Firmware** : composant `lang_model` avec lazy loading + prefetch ; intégration world model.
5. **Firmware** : flash des poids (Transformer 340 Ko + PFor 44 Mo sur SD) ; mesure latence.
6. **Firmware** : coexistence SNN + PFor + écran + audio (A/B/A/B).

## 8. Métriques de succès

- Latence decode < 200 ms/token (speculative decoding).
- b/o <= 1.5 (actuel 1,74).
- Top-1 >= 35 %.
- Taille totale < 50 Mo (Transformer 0,34 + PFor 44).
- Gain cognitif prouvé sur 3 sessions réservées (sinon garder référence).

## 9. Analyse détaillée (recherche approfondie)

### RAM budget sur P4 (32 Mo PSRAM)
- PFor : PLE en Flash (13,219 Mo), tokenizer (1,270 Mo), firmware (1 Mo), cache KV INT8 (1,594 Mo), flash restante (352 Ko).
- Poids résidents en PSRAM : taille exacte à extraire de l'artefact.
- Framebuffer RGB565 568×1232 = 1,335 Mo ×2 = 2,669 Mo.
- **Max théorique des poids résidents = 27,74 Mo** après réservation KV + 2 framebuffers.
- SNN (7,3 Ko) + world model (2,2 Ko) + cache KV (147 Ko) négligeables.

### Débit publié
| Modèle | Référence | Situation sur P4 |
|---|---|---|
| PFor | 9 tok/s @ 360 MHz | Portage direct, ~10 tok/s @ 400 MHz |
| MimiModel | 1,73 tok/s @ 240 MHz | Kernels CQ2 à optimiser pour XespV |
| TinyLM PLE | 22–31 tok/s (S3 optimisé) | Kernels INT4 à porter vers XespV |
| TinyLM PLE (original) | 9,88 tok/s (S3) | Référence de base |

### Précision
- **MimiModel** : 90,8 % sélection outil, 76,2 % commandes simples, 69,6 % exactitude complète, 56,2 % commandes doubles (961 cas Mobile Actions). JSON garanti.
- **PFor** : pas de score public solide ; hallucinations reconnues par l'auteur.
- **TinyLM PLE** : perplexité TinyStories 11,41 (vs 12,58 témoin, −9,3 %) ; INT4 augmente loss de 0,055–0,061 nat (vs 0,079–0,088 témoin).

### Architecture proposée (JARVIX moteur de langage local)
- PFor (MoE + PLE + XespV) pour la conversation.
- Needle 2 (Engram + outils JSON) pour les commandes structurées.
- TinyLM (hiérarchie mémoire + INT4) pour la robustesse à la quantification.
- SNN (adaptation et contextes matériels).
- Ce n'est pas une fusion directe des poids : architecture de recherche à réentraîner.

### Accélération XespV
- PFor utilise XespV (jusqu'à 30x de speedup) pour les multiplications matricielles.
- Les kernels Xtensa (S3) ne sont pas réutilisables sur P4 (RISC-V) ; il faut porter vers les extensions vectorielles RISC-V.

### Partitions (pattern Meck-P4)
```
nvs,      data, nvs,     ,         0x6000,
phy_init, data, phy,     ,         0x1000,
factory,  app,  factory, ,         10M,
model,    data, spiffs,   ,         5168K,
```

## 9. Risques

- PFor est instable (12B tokens) ; réponses incohérentes possibles.
- PFor est anglais ; le français nécessite un entraînement dédié.
- Pas de build ESP-IDF ni flash ici ; P3 conditionné au SDK.
- Si PFor ne bat pas la référence : garder le comportement de référence.

## Sources
- PFor : https://github.com/cyfrit/p-for-llm (MIT)
- Needle 2 : https://github.com/memovai/mimimodel (Cactus Compute)
- TinyLM PLE : https://github.com/slvDev/esp32-ai (28.9M, 9.5 tok/s)
- RWKV : https://github.com/BlinkDL/RWKV-LM (O(1) mémoire)
- Meck-P4 : https://github.com/pelgraine/Meck-P4 (ESP32-P4, partitions, audio)
- gat45/p4 : analyse complète (JARVIX-TRAIL, RWKV, SNN)