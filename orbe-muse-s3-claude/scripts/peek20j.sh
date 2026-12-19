cd /dev/shm/aio.xgGQq6/aio/esp32/components/muse
grep -n "IN_BYTES\|MP3_BUF\b\|MP3_BUF)" muse_chat_session.cpp | head -20
grep -n "static void \*psram_alloc\|psram_alloc(size_t" -A8 muse_chat_session.cpp | head -14
