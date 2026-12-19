"""Right-size the local USB self-test, without changing real Muse reply limits."""
from hashlib import sha256
from pathlib import Path
import sys

root = Path(sys.argv[1]) / "components/muse"
# 153 frames of 576 samples at 24 kHz. Leave headroom for resampling.
if sha256((root / "test_reply.mp3").read_bytes()).hexdigest() != (
        "d219062cdbf9ed59b149266653c2ba0e0f8517840de68272c7bdf5f9bedbc10f"):
    raise SystemExit("Measure the new MP3 before changing the test buffer")
path = root / "muse_chat_session.cpp"
src = path.read_text()
for old, new in [
    ("size_t cap = MIC_RATE * 10;", "size_t cap = MIC_RATE * 4;  // pinned 3.672 s test clip"),
    ("if (!dec || !pcm || !out) {", """if (!dec || !pcm || !out) {
        ESP_LOGW(TAG, "mp3 selftest: allocation failed");"""),
    ("""MALLOC_CAP_SPIRAM) != pdPASS) {
        return 0;
    }
    ulTaskNotifyTake""", """MALLOC_CAP_SPIRAM) != pdPASS) {
        ESP_LOGW(TAG, "mp3 selftest: task failed");
        return 0;
    }
    ulTaskNotifyTake"""),
]:
    if src.count(old) != 1:
        raise SystemExit(f"Unexpected SDK source for {old}")
    src = src.replace(old, new)
path.write_text(src)
