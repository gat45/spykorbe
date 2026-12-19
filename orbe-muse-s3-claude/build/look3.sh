W=/dev/shm/aio.ryVa8x/aio/esp32/components/muse
grep -n "hint" $W/muse_state.c | head -30
grep -rn "muse_state_set_hint(" $W --include=*.c --include=*.cpp | head -8
sed -n 3800,3870p $W/muse_ui.c
