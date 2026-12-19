cd /dev/shm/aio.xgGQq6/aio/esp32/components/muse || exit 1
grep -n "define MP3_BUF (128\|define IN_BYTES (MIC_RATE \* 2 \* 2)\|static bool send_note_part\|mark(M_RELEASE);" muse_chat_session.cpp
n=$(grep -n "static bool send_note_part" muse_chat_session.cpp | cut -d: -f1); sed -n "$((n-3)),$((n+22))p" muse_chat_session.cpp
grep -n "static int64_t now_us\|inline int64_t now_us\|now_us(void)" muse_chat_session.cpp | head -3
