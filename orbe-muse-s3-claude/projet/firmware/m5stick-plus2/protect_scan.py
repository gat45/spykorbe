"""Apply after diagnostic_overlay.py, in a disposable Plus2 build."""
from pathlib import Path
import sys

app = Path(sys.argv[1]) / "main/app.c"
data = app.read_text()
anchor = '    if (!operation_gate_take(0, "Muse Wi-Fi nap")) return false;'
if data.count(anchor) != 1:
    raise SystemExit("Unexpected SDK nap gate")
app.write_text(data.replace(anchor, anchor + """
    // The setup scan runs outside the operation gate. Let the keeper retry
    // on its next tick instead of disconnecting during that scan.
    if (atomic_load_explicit(&s_scan_refresh_flags, memory_order_acquire)
            & SCAN_REFRESH_RUNNING) {
        ESP_LOGI(TAG, "orb_wifi nap_deferred=1");
        operation_gate_give();
        return false;
    }"""))
