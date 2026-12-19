cd /dev/shm/aio.xgGQq6/aio/esp32/components/muse
echo "== files"; ls | grep -iE "call|voice|sbc|headset|resamp" 
echo "== voice_t / ring"; grep -rn "voice_push\|voice_pull\|typedef struct.*voice\|VOICE_\|ring\[" --include=*.c --include=*.h . | grep -v "^./headset.c:1[67]" | head -20
echo "== call playback"; grep -n "audio_delta\|played\|prime\|PRIME\|jitter\|muse_audio_write\|DEFER\|CALL_OUT" muse_call*.c* 2>/dev/null | head -40
echo "== sbc"; grep -rn "bitpool\|plus2_sbc_format\|SBC_\|sbc_" --include=*.c --include=*.h . | head -15
