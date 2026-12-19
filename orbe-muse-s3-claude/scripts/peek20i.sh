cd /dev/shm/aio.xgGQq6/aio/esp32
grep -rn -A2 "xTaskCreatePinnedToCore\|xTaskCreateStaticPinnedToCore\|xTaskCreatePinnedToCoreWithCaps" components main 2>/dev/null | grep -v "^--$" | tr -s ' ' | paste - - - | sed -E 's/\s+/ /g' | cut -c1-230 | head -40
