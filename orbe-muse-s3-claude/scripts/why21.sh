W=/dev/shm/aio.xgGQq6
n=$(wc -l < $W/build.log); echo "lines $n"
grep -n -E "Error|error:|FAILED|Traceback|Exception|ValueError|Configuring incomplete" $W/build.log | head -12
grep -n -A12 -E "Traceback|CMake Error" $W/build.log | head -40 | cut -c1-240
