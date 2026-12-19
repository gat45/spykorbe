W=/dev/shm/aio.ryVa8x/aio/esp32/components/muse
D=/mnt/h/memllm/.wsl-tmp/ref26; mkdir -p $D
cp $W/avatar/orb_worker.h $W/muse_ui.c $W/avatar/muse_pixel.c $W/headset.c $D/
sed -n 670,720p $W/muse_audio.c > $D/muse_audio_670.c
grep -n "muse_pixel\|text\|font\|draw_str\|draw_text\|ROWS\|band" $W/muse_ui.c | head -60
