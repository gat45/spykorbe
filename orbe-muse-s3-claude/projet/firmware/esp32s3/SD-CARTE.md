# Carte SD sur la Waveshare ESP32-S3-Touch-AMOLED-1.8 — ce que dit la doc (18/12/2026)

## Câblage (confirmé par deux sources concordantes)
| Signal | GPIO | Source |
|---|---|---|
| CLK | 2 | BSP `waveshare/esp32_s3_touch_amoled_1_8` 2.0.3, `include/bsp/esp32_s3_touch_amoled_1_8.h` l.62 ; Arduino `Mylibrary/pin_config.h` l.34 |
| CMD | 1 | idem l.61 ; pin_config.h l.35 |
| D0 | 3 | idem l.60 ; pin_config.h l.36 |
| D1-D3, CD, WP | non câblés | BSP `bsp_sdcard_mount()` : `.width = 1`, `SDMMC_SLOT_NO_CD/WP` |

- Bus **SDMMC 1 bit** (pas SPI malgré le titre « SPI interface » du wiki, qui donne CS=EXIO7, MOSI=1, MISO=3, SCK=2 : mêmes fils).
- L'exemple Arduino `14_LVGL_SD_Test.ino` met la **broche 7 de l'extenseur XCA9554 (0x20) à l'état haut** avant `SD_MMC.begin("/sdcard", true)`. Le BSP ESP-IDF ne le fait pas dans `bsp_sdcard_mount()` : à faire nous-mêmes avant le montage (à vérifier sur la carte).
- Aucun conflit dans Muse s3-18 : GPIO 1, 2, 3 ne servent à rien d'autre (I2C 14/15, I2S 9/16/45/8/10, ampli 46, écran 4-7/11/12, tactile 21). Muse remet à zéro EXIO 0-2 seulement.
- Muse embarque déjà ce BSP (`idf_component.yml`, `board_waveshare_s3_18.c`) : `bsp_sdcard_mount()` est disponible sans nouvelle dépendance. Muse ne l'appelle pas aujourd'hui.
- `CONFIG_BSP_SD_FORMAT_ON_MOUNT_FAIL` vaut **n** par défaut : une carte illisible n'est jamais formatée. À garder ainsi.
- Carte FAT exigée (README `examples/esp-idf/09_sdmmc`). Taille max non documentée.

## RAID 0 flash + SD : non
- FatFs/VFS d'ESP-IDF n'ont pas de RAID ni d'agrégation de volumes ; il faudrait écrire une couche bloc maison.
- ~~Débits théoriques : flash QIO 80 MHz ≈ 40 Mo/s~~ : faux en pratique, voir ci-dessous.

### Doc officielle Espressif (ajout du 18/12, corrige l'estimation ci-dessus)
Sortie d'exemple de `examples/storage/perf_benchmark` (README master ; une exécution, puce non précisée, blocs de 64 Ko) :

| Support | Écriture brute | Lecture brute | Écriture FATFS (nouveau fichier) | Lecture FATFS |
|---|---|---|---|---|
| Flash SPI interne | 0,647 Mo/s | 7,739 Mo/s | 0,059 Mo/s | 7,694 Mo/s |
| SD SDMMC **4 fils**, 40 MHz | 12,692 Mo/s | 16,212 Mo/s | 10,022 Mo/s | 15,932 Mo/s |
| SD SDMMC **1 fil** (notre carte) | non publié | non publié | non publié | non publié |

- SD 1 fil : extrapolation non mesurée ≈ 1/4 du 4 fils, soit ~3-4 Mo/s à 40 MHz (`SDMMC_FREQ_HIGHSPEED`, défaut 20 MHz).
- `sdmmc_host` (ESP32-S3) : 1 ou 4 fils pour une SD ; Default Speed 20 MHz, High Speed 40 MHz ; fractions entières de 40 MHz seulement ; pas de commutation de tension, donc pas d'UHS réel ; tampons DMA alignés sur 4 octets.
- `spi_flash_concurrency` : pendant une opération flash par l'API (lecture ou écriture SPI1), caches coupés, l'autre cœur tourne à vide, toutes les tâches suspendues, seules les interruptions en IRAM continuent. `speed.html` : l'exécution des tâches est complètement suspendue pendant l'écriture flash. Les lectures par `esp_partition_mmap` passent par le cache et n'ont pas ce coût.
- `fatfs.html` : volumes indépendants (`CONFIG_FATFS_VOLUME_COUNT`), découpage d'un disque en partitions ; aucune mention de RAID, d'entrelacement ou de concaténation.

Calcul pour un RAID 0 SD 1 fil + flash (non mesuré) :
- Parts égales (2 × le plus lent) : lecture ≈ 7 Mo/s, comme la flash seule (7,7) ; écriture ≈ 1,3 Mo/s, pire que la SD seule (~3).
- Parts pondérées : lecture ≈ 7,7 + 3,5 ≈ 11 Mo/s (+40 %) en théorie, mais chaque accès flash gèle les deux cœurs et retarde les interruptions de la SD : gain réel inconnu. Écriture ≈ +20 % sur la SD seule, au prix d'un gel du système à chaque écriture flash.
- Sans RAID, mieux : écrire sur la SD seule (~5× la flash, sans gel) ; lire les modèles en flash par `esp_partition_mmap` ou en PSRAM.
- Place disponible en flash : 4 Mo (ota_1), ce qui supprimerait la mise à jour OTA ; une SD retirée perd tout le volume.
- Pour gagner en débit SD il faudrait 4 bits : impossible, D1-D3 ne sont pas câblés.

## Usage retenu (proposé)
SD = stockage séparé : journaux `hwj` du JEPA (tampon PSRAM, écriture par blocs), poids des modèles (SNN, JEPA, Orbe V2) chargés en PSRAM au démarrage, mémoire de l'Orbe.

Sources Espressif : https://raw.githubusercontent.com/espressif/esp-idf/master/examples/storage/perf_benchmark/README.md, https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/sdmmc_host.html, https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/spi_flash/spi_flash_concurrency.html, https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/performance/speed.html, https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/storage/fatfs.html (v6.1.1).
Sources Waveshare : https://github.com/waveshareteam/ESP32-S3-Touch-AMOLED-1.8 (examples/arduino-v2/libraries/Mylibrary/pin_config.h, examples/arduino-v2/examples/14_LVGL_SD_Test/14_LVGL_SD_Test.ino, examples/esp-idf/09_sdmmc), https://www.waveshare.com/wiki/ESP32-S3-Touch-AMOLED-1.8, composant ESP Registry waveshare/esp32_s3_touch_amoled_1_8 2.0.3 (cache local ESP-IDF).
