D=/home/videl/spykorbe-s3/idf/components/bt/host/bluedroid/btc/profile/std/a2dp
n=$(grep -n "^static BOOLEAN bta_av_co_audio_codec_build_config" $D/bta_av_co.c | tail -1 | cut -d: -f1); sed -n "$n,$((n+45))p" $D/bta_av_co.c
sed -n 224,270p $D/bta_av_co.c
grep -n "bta_av_co_audio_codec_reset\b" -A25 $D/bta_av_co.c | grep -v "^--" | sed -n '/^[0-9]*:void bta_av_co_audio_codec_reset/,+25p'
