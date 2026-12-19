W=/dev/shm/aio.xgGQq6/aio
f=$(grep -rl --include=*.c "voice over A2DP" $W 2>/dev/null | head -1); echo "FILE $f"; [ -n "$f" ] || exit 1; wc -l < $f
grep -n -E "esp_a2d_|MEDIA_CTRL|pcm\(|primed|PRIME|underruns|voice_pull|ROUTE_MUSIC|case 'p'|static void command|stage=|AUDIO_STATE|CONNECTION_STATE|register_data_callback" $f | head -70
