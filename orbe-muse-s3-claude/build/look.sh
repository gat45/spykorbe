W=$(ls -dt /dev/shm/aio.* | head -1); echo $W
cd $W/aio/esp32 || exit 1
m=components/muse
grep -rln "muse_pixel_scale\|muse_pixel_render" --include=*.c --include=*.h --include=*.cpp main components 2>/dev/null | head
wc -l $m/avatar/orb_worker.h
grep -rn "headset_write" --include=*.c --include=*.cpp --include=*.h main components | head
