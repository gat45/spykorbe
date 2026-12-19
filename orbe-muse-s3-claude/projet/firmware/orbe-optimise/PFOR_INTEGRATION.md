# Integration PFor-LLM (181 M params) sur ESP32-P4

Source : https://github.com/cyfrit/p-for-llm (MIT)
Carte cible : WT9932P4-Tiny / T-Display P4 (ESP32-P4, 32 Mo PSRAM, 16 Mo flash, SD card).

## Architecture PFor
- 180.9 M params, 12 couches, MoE (29 experts, Top-1), hidden 192, vocab 32768, ctx 1024.
- Quantification W1.58A8 (ternary poids, 8-bit activations).
- MoE weights en PSRAM, PLE weights en Flash (XIP), cache/working en DIRAM.
- Acceleration XespV (jusqu'a 30x).
- ~9 tok/s sur ESP32-P4 @ 360 MHz.
- Poids : 44 Mo (SD card, pas flash).
- Capacites : chat + agent (tool use), instable (entraînement limité).

## Integration avec ORBE (SNN + world model + LLM)

```
Observation Muse (10 Hz)
        |
   SNN (200 cellules) -> 11 taux + anticipation
        |
   World model -> phase + demande 5 ressources
        |
   Garde deterministe (heap, DMA, PSRAM, SD card, deadlines)
        |
   [si repos + blocs suffisants + SD card presente]
        |
   PFor-180M (prefill + decode, 9 tok/s) -> reponse courte
        |
   JEPA critique -> score de coherence
        |
   Sortie + journal (regret)
```

## Coexistence SNN + PFor

- PFor utilise ~44 Mo (SD card) + PSRAM pour MoE + DIRAM pour cache.
- SNN : 7,3 Ko PSRAM + 6 000 o etats.
- World model : 2,2 Ko PSRAM + 892 o NVS.
- Total actif : ~44 Mo (SD) + ~1 Mo PSRAM (PFor) + ~10 Ko (SNN+world).
- L'ecran (MIPI DSI) et les pilotes radio consomment aussi de la PSRAM.

## Points d'attention
- PFor cible WT9932P4-Tiny @ 360 MHz (P4 v1.3). T-Display P4 (v3) tourne a 400 MHz -> potentiellement plus rapide.
- Ne pas flasher directement le firmware PFor (cible une autre carte) ; porter le runtime.
- Les poids (44 Mo) necessitent une SD card (pas de flash interne suffisante).
- La coexistence avec l'ecran (MIPI DSI) et le SNN reste a valider.
- PFor est instable (entraînement limité sur 12B tokens) ; les reponses peuvent etre incoherentes.

## Comparaison avec nos modeles

| Modele | Params | b/o | Taille | Vitesse | Langue |
|---|---:|---:|---:|---:|---|
| Transformer propre | 328 k | 1,74 | 340 Ko | a mesurer | FR (TinyStories) |
| GRU | 42 k | 2,29 | 42 Ko | a mesurer | FR |
| PFor-180M | 181 M | - | 44 Mo (SD) | 9 tok/s | EN (FineWeb/DCLM) |
| TinyTalk 2 | 8 M | - | 4,5 Mo | 5 tok/s | EN |

## Limites de PFor-LLM
- **Instable** : entraînement limité (12B tokens), réponses souvent incohérentes.
- **Anglais uniquement** : vocabulaire Qwen3.5 pruné, pas de français natif.
- **SD card obligatoire** : 44 Mo de poids, pas de flash interne suffisante.
- **Mémoire** : MoE en PSRAM (~1 Mo) + PLE en flash XIP ; coexistence avec SNN + world model + écran à valider.
- **Latence** : 9 tok/s = ~111 ms/token ; pour 32 tokens = ~3,5 s par réponse.
- **Agent** : outils fixes (search/replace), pas généraliste.
- **Pas de mémoire de conversation** : pas de contexte multi-tour persistant.
- **Entraînement** : nécessite RTX 5060 Ti + 12B tokens ; pas reproductible facilement.

## Plan d'integration PFor
1. Cloner PFor, compiler le runtime pour T-Display P4 (ESP-IDF 5.4+).
2. Valider l'inference seule (chat terminal) -> mesurer latence/RAM.
3. Ajouter le SNN + world model comme contexte (prefix numerique).
4. Integrer la garde de ressources (heap, DMA, PSRAM).
5. Tester la coexistence ecran + radio + SNN + PFor.
6. Ajouter le JEPA critique (optionnel).