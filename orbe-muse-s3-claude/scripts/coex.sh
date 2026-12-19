I=/home/videl/spykorbe-s3/idf
f=$(find $I/docs -name 'coexist.rst' -path '*en*' | head -1); echo "doc=$f"
grep -n -i -E 'sco|hfp|a2dp' "$f" | head -20
grep -rn -l 'esp_coex_preference_set' $I/components 2>/dev/null | head -5
grep -rn 'ESP_COEX_PREFER_' $I/components/esp_coex/include 2>/dev/null | head -5
