"""Move non-DMA buffers only, on the PSRAM-equipped Plus2."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
for path, decl in [
    ("components/muse/muse_audio.c", "    static int16_t buf[N];"),
    ("main/wifi_mgr.c", "static struct { char ssid[SSID_MAX + 1]; uint8_t kinds; uint32_t heard; } s_heard[HEARD_MAX];"),
]:
    p = root / path
    s = p.read_text()
    if s.count(decl) != (2 if "audio" in path else 1):
        raise SystemExit(f"Unexpected declaration in {path}")
    # Chirp and optional notification buffers are copied before I2S writes.
    # The Wi-Fi history is a task-level SSID cache, separate from radio DMA.
    s = s.replace(decl, decl.replace("static ", "EXT_RAM_BSS_ATTR static ", 1))
    p.write_text('#include "esp_attr.h"\n' + s)
