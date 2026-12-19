# Setup Heltec WiFi LoRa 32 V4 (WSL2) pour lang-fr

## Compatibilite materielle
- Heltec V4 : ESP32-S3R2, 512 Ko SRAM, **2 Mo PSRAM**, 16 Mo flash.
- V4-R8 : 8 Mo PSRAM (recommande pour TinyTalk).
- Le Transformer (340 Ko) + GRU (42 Ko) + cache KV (147 Ko) tiennent dans 2 Mo PSRAM.
- TinyTalk 2 (4,5 Mo) necessite la variante R8 (8 Mo PSRAM).

## Etat actuel
- WSL2 : pas d'ESP-IDF, pas de device USB visible.
- Il faut installer ESP-IDF et faire le passthrough USB (usbipd).

## Partition pour les poids (pattern Meck-P4)

```
# partitions_model.csv
nvs,      data, nvs,     ,         0x6000,
phy_init, data, phy,     ,         0x1000,
factory,  app,  factory, ,         10M,
model,    data, spiffs,   ,         5168K,
```
Activer avec `CONFIG_PARTITION_TABLE_CUSTOM_FILENAME="partitions_model.csv"`.

## Compatibilite avec lilygop4recovery

Le depot `gat45/lilygop4recovery` fournit un Recovery autonome pour le T-Display P4.
- Recovery attend des BIN applicatifs (app-only), pas des images fusionnees.
- Partition `model` (5168K SPIFFS) pour les poids du LLM.
- Emulateur `esp-emu` disponible pour tester.
- Meck-P4 0.9.2 Wi-Fi (ESP-AT sur C6) comme firmware de reference.

Pour tester sur l'emulateur :
```bash
esp-emu --chip esp32p4 --firmware <merged_image.bin>
```

## Etapes (WSL2 Ubuntu)

### 1. Installer ESP-IDF
```bash
cd ~
git clone -b v5.3 --recursive https://github.com/espressif/esp-idf.git
cd esp-idf
./install.sh esp32s3
source export.sh
echo 'source ~/esp-idf/export.sh' >> ~/.bashrc
```

### 2. Passthrough USB (Windows PowerShell admin)
```powershell
winget install --id dorssel.usbipd-win
usbipd list
usbipd bind --busid <BUSID>
usbipd attach --wsl --busid <BUSID>
```
Puis dans WSL : `ls /dev/ttyUSB*` ou `/dev/ttyACM*`.

### 3. Copier le projet
```bash
cp -r /mnt/h/memllm/muse-spyke-orbe-claude/firmware/orbe-optimise/lang-fr ~/lang-fr
cd ~/lang-fr
```

### 4. Copier les poids
```bash
cp artifacts/c/transformer_q8.h firmware_integration/
cp artifacts/c/transformer_vectors.h firmware_integration/
```

### 5. Build (squelette)
```bash
cd firmware_integration
idf.py set-target esp32s3
idf.py build
idf.py -p /dev/ttyUSB0 flash monitor
```

## Limites
- Pas de SDK Muse sur Heltec (pas d'audio/BT) ; adapter le code.
- LoRa/SX1262 : desactiver ou gerer (conflit avec certains GPIO).
- OLED 0.96" : adapter l'affichage.
- Pas de PSRAM sur V3 : utiliser uniquement GRU + SNN.