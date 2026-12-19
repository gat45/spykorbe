# Statut du build firmware

Date : 18 decembre 2026

## Build reussi (sans poids)
- ESP-IDF 6.0.3 (spykorbe-s3), toolchain xtensa-esp32s3-elf-gcc 15.2.0.
- Build minimal (main.c vide) : SUCCES (bootloader + partition table).
- Le code C compile (transformer_step.c, lang_model.c, world_guard.h, finite_guard.h).

## Probleme : poids en DRAM
- transformer_q8.h (1.2 Mo) contient des `static const` arrays.
- Le linker place ces arrays en DRAM (dram0_0_seg) au lieu de flash (rodata).
- DRAM overflow : 7488 octets.
- Cause : `-fdata-sections` + layout par defaut ESP32-S3.

## Solutions possibles
1. **Charger les poids depuis la flash (mmap)** : stocker transformer_q8.h comme fichier
   binaire dans une partition SPIFFS, lire avec esp_partition, mapper en memoire.
   C'est ce que fait PFor (44 Mo sur SD card).
2. **Utiliser EXT_RAM_BSS_ATTR** : placer les poids en PSRAM (8 Mo disponibles).
   Necessite de modifier le header genere.
3. **Reduire le modele** : utiliser le GRU (42 Ko) au lieu du Transformer (340 Ko).
4. **Compiler avec -fno-data-sections** : peut forcer les arrays en flash.

## Recommandation
Option 1 (flash mmap) est la plus propre et scalable. PFor l'utilise.
Option 2 (PSRAM) est le plus simple a implementer.

## Prochaines etapes
1. Modifier export_transformer.py pour generer un fichier binaire (.bin) au lieu de .h.
2. Implementer le chargement mmap dans lang_model.c.
3. Rebuilder et tester sur l'emulateur (esp-emu).