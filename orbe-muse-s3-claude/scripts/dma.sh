f=/home/videl/spykorbe-s3/muse/esp32/components/muse/boards/board_m5stack_stickc_plus2.c
grep -n -E "dma_desc_num|dma_frame_num|I2S_CHANNEL_DEFAULT_CONFIG|SLOT_MODE|DATA_BIT_WIDTH|MUSE_AUDIO_RATE|i2s_new_channel" $f
grep -rn "define MUSE_AUDIO_RATE" /home/videl/spykorbe-s3/muse/esp32/components/muse | head -3
