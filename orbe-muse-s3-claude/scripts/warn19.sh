W=/dev/shm/aio.xgGQq6
M=$W/aio/esp32/components/muse
touch $M/headset.c $M/muse_voice.c $M/plus2_hfp.c $M/avatar/orb_worker.c 2>/dev/null
ls $M/avatar/*.c | head -3 | xargs touch
cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
M6=1 REUSE=$W OUT=/mnt/e/temp/claude/s/601345956270/scratchpad/out18 bash build-allinone.sh 2>&1 | grep -E 'warning:|error:|test_recovery|Muse-Plus2' | grep -v -E 'Kconfig|deprecated' | cut -c1-220 | head -20
