W=/dev/shm/aio.jctaK4; M=$W/aio/esp32/components/muse
grep -c "i2s_new_channel" $M/boards/board_m5stack_stickc_plus2.c
grep -c "ORB_FC_LAGS" $M/avatar/forecast.h
grep -n "s25" $M/avatar/orb_worker.h $M/avatar/muse_pixel.c | cut -c1-140
grep "warning: " $W/build.log | grep -E "avatar|muse_pixel|orb_" | sed "s|$W/aio/esp32/||" | sort -u | head
