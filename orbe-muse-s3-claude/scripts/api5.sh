D=/home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/btc/profile/std/a2dp
sed -n 1772,1800p $D/bta_av_co.c
grep -rn "define BTC_AV_EXT_CODEC\|BTC_AV_EXT_CODEC " /home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/common/include/common/*.h | head
grep -n "codec_pref_cfg\b\|codec_pref_cfg\.\|set_pref_mcc\|SET_PREF" $D/*.c | head -15
