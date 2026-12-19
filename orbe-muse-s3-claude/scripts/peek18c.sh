M=/dev/shm/aio.xgGQq6/aio/esp32/components/muse
cd $M
awk 'NR>=2040 && NR<=2290 && /muse_voice_call_(stop|hang|end)|plus2_take_key|ended = |ended=|static void run_call|is_live|MUSE_VC_|live/ {print NR": "$0}' muse_voice.c | cut -c1-170
grep -n "void muse_voice_call_stop\|void muse_voice_call_hang\|bool muse_voice_call_live\|muse_voice_call_status\|int muse_voice_call_state" muse_voice_call.cpp muse_voice_call.h ../../main/*.h 2>/dev/null | head
grep -n "muse_voice_call_" include/muse_voice_call.h 2>/dev/null | head -30
