set -e
W=/dev/shm/aio.xgGQq6
cd $W/aio/esp32
python3 - <<'PY'
import sys
src=open('/mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2/plus2_m6.py',encoding='utf-8').read()
sys.argv=['x','.']
exec(src[:src.index('# 1. Offline')]+src[src.index('# 23. RAM during A2DP'):])
PY
cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
M6=1 REUSE=$W OUT=/mnt/e/temp/claude/s/601345956270/scratchpad/out23 bash build-allinone.sh 2>&1 | grep -E 'error|test_recovery|Muse-Plus2|FAILED|DIRAM|IRAM|Flash|Total' | cut -c1-200 | head -30
echo "== generated:"; grep -n "define BTC_MEDIA_AA_BUF_SIZE\|define MAX_OUTPUT_A2DP_SRC_FRAME_QUEUE_SZ" $W/build/plus2_sbc.c
. /home/videl/spykorbe-s3/idf/export.sh >/dev/null 2>&1
python3 bluetooth/test_sbc.py "$IDF_PATH" $W/build/plus2_sbc.c
grep -c "plus2_sbc.c.obj" $W/build/muse-gadget.map; grep -c "btc_a2dp_source.c.obj" $W/build/muse-gadget.map || true
