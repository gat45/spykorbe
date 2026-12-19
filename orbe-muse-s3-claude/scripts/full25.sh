cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
PLUS2_LOCAL_AUDIO=1 M6=1 OUT=/mnt/e/temp/claude/s/601345956270/scratchpad/out25 bash build-allinone.sh > /mnt/e/temp/claude/s/601345956270/scratchpad/build25.log 2>&1
echo "exit=$?"
grep -E "Workspace|test_recovery|Muse-Plus2|error|local microphone|plus2_m6:|IRAM |DRAM|Total" /mnt/e/temp/claude/s/601345956270/scratchpad/build25.log | cut -c1-200 | tail -40
W=$(grep -o "/dev/shm/aio\.[A-Za-z0-9]*" /mnt/e/temp/claude/s/601345956270/scratchpad/build25.log | head -1)
grep -c "i2s_new_channel" $W/aio/esp32/components/muse/boards/board_m5stack_stickc_plus2.c
grep -n "local audio disabled" $W/aio/esp32/components/muse/boards/board_m5stack_stickc_plus2.c | head -2
