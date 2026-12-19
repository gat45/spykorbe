W=/dev/shm/aio.XgDZ2Y
grep -E "error:|undefined reference|FAILED|Error" $W/build.log | sed "s|$W/aio/esp32/||" | sort -u | head -20
tail -5 $W/build.log
