M=/dev/shm/aio.xgGQq6/aio/esp32/components/muse
cd $M
echo "### voice: press / can_record / recorded / headset call"
grep -n -E "s_press_at_us = |static bool can_record|plus2_hfp_call|headset_command|plus2_note_sco|plus2_reply_a2dp|headset call start|recorded %.2fs" muse_voice.c | cut -c1-170
echo "### plus2_hfp.c key lines"
grep -n -E "sco_lost|stop_key ?=|hanging|requested ?=|static void event|ESP_HF_AUDIO_STATE_EVT|case ESP_HF_CHUP|case ESP_HF_BVRA|plus2_hfp_tick|void plus2_hfp_call|esp_hf_ag_audio_connect|esp_hf_ag_audio_disconnect" plus2_hfp.c | cut -c1-170
echo "### orb_worker M6 block"
grep -n -E "plus2_reply_a2dp|plus2_note_sco|headset_command" orb_worker.h 2>/dev/null | cut -c1-170
grep -rn -l "plus2_reply_a2dp\|headset_command('v')" . | head
