set -e
W=/dev/shm/aio.ryVa8x
cd $W/aio/esp32
P=/mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2/plus2_m6.py
python3 - "$P" <<'PY'
import sys
p=sys.argv[1]
src=open(p,encoding='utf-8').read()
sys.argv=['x','.']
exec(src[:src.index('# 1. Offline')]+src[src.index('# 26. The Orbe talks'):],{'__file__':p,'__name__':'s26'})
PY
cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
PLUS2_LOCAL_AUDIO=1 M6=1 REUSE=$W OUT=/mnt/h/memllm/.wsl-tmp/out26 bash build-allinone.sh > /mnt/h/memllm/.wsl-tmp/build26.log 2>&1 || echo "build exit=$?"
grep -E 'error|warning: |test_recovery|Muse-Plus2|FAILED|DRAM|IRAM|Flash|undefined' /mnt/h/memllm/.wsl-tmp/build26.log | grep -v Wdeprecated | cut -c1-240 | head -40
