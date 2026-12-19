cd /dev/shm/aio.xgGQq6/aio/esp32
f=$(grep -rl "key == 'p'" --include=*.c . | head -1); echo $f
grep -n "key == 'p'\|pcm=\|begin_stream\|test\|mp3\|play =\|play=" $f | head -40
