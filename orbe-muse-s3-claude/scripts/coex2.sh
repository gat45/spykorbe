I=/home/videl/spykorbe-s3/idf
grep -n -B12 -A3 'esp_coex_preference_set' $I/components/esp_coex/include/esp_coexist.h | head -40
f=$I/docs/en/api-guides/coexist.rst
grep -n -i -E 'BR/EDR|classic|connected|traffic|C1|unstable' $f | head -30
