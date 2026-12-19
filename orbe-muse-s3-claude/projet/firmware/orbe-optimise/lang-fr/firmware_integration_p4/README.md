# Integration complete ESP32-P4 (T-Display P4) : SNN + ANN + LLM

Base sur Meck-P4 (ESP-IDF v5.4.1, ESP32-P4, 32 Mo PSRAM, 16 Mo flash).
Pas de SDK Muse. Autonome.

## Structure
```
firmware_integration_p4/
├── CMakeLists.txt
├── sdkconfig.defaults
├── partitions.csv
├── main/
│   ├── CMakeLists.txt
│   ├── main.c
│   ├── world_guard.h
│   ├── finite_guard.h
│   ├── agent_personality.h
│   ├── lang_model.h / lang_model.c
│   └── transformer_step.c
├── components/
│   └── snn/
│       └── cortex.h   (copier depuis muse-spyke-orbe)
└── (poids : copier artifacts/c/*.h ici)
```

## Composants C disponibles
- `world_guard.h` : garde heap/DMA/PSRAM.
- `finite_guard.h` : garde NaN/Inf, sanitation, bornes.
- `agent_personality.h` : prefix de prompt (regles, contraintes, preferences).
- `lang_model.h/c` : API LLM (init, generate, reset).
- `transformer_step.c` : inference Transformer C (cache KV, Q8).
- `cortex.h` : SNN 200 cellules (depuis muse-spyke-orbe).
- `transformer_q8.h` + `transformer_vectors.h` : poids Q8.

## Build
```bash
idf.py set-target esp32p4
idf.py build
idf.py -p /dev/ttyACM0 flash monitor
```

## Ressources
- PSRAM 32 Mo : SNN (7,3 Ko) + world (2,2 Ko) + Transformer (340 Ko) +
  cache KV (147 Ko) + audio buffers + LVGL.
- Flash 16 Mo : firmware (~2 Mo) + poids (5 Mo partition model) + OTA.
- CPU 360 MHz dual RISC-V : PIE non disponible, utiliser RISC-V vector ext.

## Limites
- Pas d'audio/BT/Wi-Fi (a ajouter selon besoin).
- LoRa/SX1262 : desactiver si non utilise.
- RISC-V vector : adapter les noyaux esp-dsp.