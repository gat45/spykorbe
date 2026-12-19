grep "warning: " /dev/shm/aio.XgDZ2Y/build.log | grep -E "board_m5stack|headset|plus2|muse_audio|muse_voice" | sed "s|/dev/shm/aio.XgDZ2Y/aio/esp32/||" | sort -u | head
