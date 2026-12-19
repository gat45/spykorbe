D=/home/videl/spykorbe-s3/idf
f=$D/docs/en/api-guides/coexist.rst
grep -n -iE "BA_WIN|AMPDU|sco|esco|hfp|a2dp|prefer|throughput|TCP_WND|SND_BUF|recommend|buffer" $f | head -40
echo ---esco
grep -rn -iE "esco_parameters_for_codec|ESCO_CODEC_CVSD|S4|T2|packet_types|max_latency|retransmission_effort" $D/components/bt/host/bluedroid/stack/btm/btm_sco.c $D/components/bt/host/bluedroid/bta/ag/bta_ag_sco.c $D/components/bt/host/bluedroid/device/esco_parameters.c 2>/dev/null | head -30
ls $D/components/bt/host/bluedroid/device/ 2>/dev/null | head
