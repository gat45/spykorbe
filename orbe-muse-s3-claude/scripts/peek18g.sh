M=/dev/shm/aio.xgGQq6/aio/esp32/components/muse
cat $M/headset.h | grep -v '^\s*$' | head -30
n=$(grep -n 'static bool hs_auto;' $M/avatar/orb_worker.h | cut -d: -f1); sed -n "$((n-22)),$((n+12))p" $M/avatar/orb_worker.h
grep -n "retry_t\|retry\.\(enabled\|count\|left\|tries\)\|exhaust\|give up\|giving up" $M/headset.c | head -20
