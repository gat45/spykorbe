F=/dev/shm/aio.xgGQq6/build/sdkconfig
ls -la $F | cut -c1-80
grep -iE "PINNED|_CORE_ID|CORE_[01]=|AFFINITY" $F | grep -v "^#" | head -20
