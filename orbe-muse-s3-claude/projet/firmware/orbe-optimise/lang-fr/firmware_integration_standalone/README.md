# Integration standalone (sans Muse) : SNN + ANN + LLM sur Heltec V4

Pas de SDK Muse. Cible : Heltec WiFi LoRa 32 V4 (ESP32-S3R2, 2 Mo PSRAM,
16 Mo flash) ou tout ESP32-S3 avec PSRAM.

## Composants
- `snn_context.c` : SNN 200 cellules (contexte, 11 taux) — reutilise cortex.h.
- `world_guard.c` : garde de ressources (heap, bloc DMA, PSRAM) — remplace
  orb_world.h sans dependance Muse.
- `lang_model.c` / `lang_model.h` : Transformer C Q8 (reutilise le harnais).
- `main.c` : boucle principale (SNN -> garde -> LLM).

## Ordre d'execution
1. SNN step (contexte, 11 taux).
2. world_guard : si heap < seuil ou bloc DMA < seuil -> pas d'inference.
3. Si OK : lang_model_generate(prompt, out, max_new).

## Contraintes
- Pas d'allocation dans les callbacks.
- Poids en flash (mmap).
- Un seul modele actif a la fois (lazy loading).
- Sortie courte (max_new <= 32).

## Build
```bash
cd firmware_integration_standalone
idf.py set-target esp32s3
idf.py build
idf.py -p /dev/ttyUSB0 flash monitor
```

## Limites
- Pas d'audio/BT/Wi-Fi (a ajouter selon besoin).
- LoRa/SX1262 : desactiver si non utilise.
- OLED : adapter l'affichage.