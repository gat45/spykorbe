set -e
W=/dev/shm/aio.ikgCmo
cd $W/aio/esp32
python3 - <<'PY'
import sys
src=open('/mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2/plus2_m6.py',encoding='utf-8').read()
sys.argv=['x','.']
exec(src[:src.index('# 1. Offline')]+src[src.index('# 24. Radio time'):])
PY
cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
M6=1 REUSE=$W OUT=/mnt/e/temp/claude/s/601345956270/scratchpad/out24 bash build-allinone.sh 2>&1 | grep -E 'error|warning: .*headset|test_recovery|Muse-Plus2|FAILED|IRAM ' | cut -c1-220 | head -30
