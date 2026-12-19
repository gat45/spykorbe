M=/dev/shm/aio.xgGQq6/aio/esp32/components/muse
cd $M
echo "run_call callers:"; grep -n "run_call(" muse_voice.c | cut -c1-150
echo "includes:"; grep -n '#include "plus2\|#include "../plus2\|plus2_route_get' muse_voice.c | head -8
echo "count hung_up/give_up:"; grep -c '    if (c->hung_up && !c->give_up) {' muse_voice.c
echo "count EV_READY:"; grep -c 'case MUSE_VOICE_CALL_EV_READY:' muse_voice.c
echo "stop_key decl:"; grep -n 'stop_key' plus2_hfp.c | head -3
echo "plus2_route.h:"; grep -n 'ROUTE_HFP\|plus2_route_get' plus2_route.h 2>/dev/null | head -3
