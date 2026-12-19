W=/dev/shm/aio.ryVa8x/aio/esp32/components/muse
grep -n "muse_pixel.c\|avatar\|headset.c" $W/CMakeLists.txt | head
grep -rn "define ORB_RAM" $W | head -3
grep -rn "muse_settings_volume(void)" $W --include=*.h | head -3
grep -n "s_caption\[\|char s_caption" $W/muse_state.c | head
grep -n "set_caption_locked\|^static void set_hint" -A8 $W/muse_state.c | sed -n 1,30p
grep -n "orb_worker.h" -r $W --include=*.c --include=*.h | head
tail -3 /mnt/h/memllm/.wsl-tmp/build26base.log
