f=$(find /home/videl /root /dev/shm -path '*esp32_s3_touch_amoled_1_8*' -name '*.c' 2>/dev/null | head -3); echo "$f"
for x in $f; do grep -nE 'hw_gain|pa_voltage|codec_dac_voltage|pa_pin|PA_|set_out_vol|vol' $x | head -12; done
