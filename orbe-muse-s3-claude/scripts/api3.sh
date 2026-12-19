D=/home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/btc/profile/std/a2dp
sed -n 1529,1560p $D/btc_av.c
grep -n -E "^(static )?[a-zA-Z_ ]+\(|bta_av_co_sbc_caps|btc_av_sbc_default_config|bta_av_co_audio_codec_build_config|sbc_cfg_matches|A2D_SBC_IE_CH_MD_JOINT" $D/bta_av_co.c | sed -n '1,200p' | grep -n -E "sbc|codec|pref|build|caps|JOINT" | head -40
