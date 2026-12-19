set -e
cd /mnt/e/temp/claude/s/601345956270/scratchpad/mingru
gcc -O2 -I/mnt/h/memllm/muse-spyke-orbe-claude/firmware/esp32s3/avatar dump_rates.c -lm -o dump_rates
./dump_rates > rates.csv
wc -l rates.csv
