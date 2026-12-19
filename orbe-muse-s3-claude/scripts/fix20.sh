set -e
W=/dev/shm/aio.xgGQq6
f=$W/aio/esp32/components/muse/muse_chat_session.cpp
python3 - "$f" <<'PY'
import sys
p=sys.argv[1]; s=open(p).read()
a='#define MP3_BUF (76 * 1024)                /* M6: no TTS stream ever fills it */\n'
b='#define IN_BYTES (MIC_RATE * 2 * 5)        /* M6: 5 s of mic backlog, for uploads slowed by SCO */'
assert s.count(a)==1 and s.count(b)==1
s=s.replace(a,'#define MP3_BUF (128 * 1024)\n').replace(b,'#define IN_BYTES (MIC_RATE * 2 * 4)        /* M6: 4 s of mic backlog, for uploads slowed by SCO */')
open(p,'w').write(s); print('workspace: 4 s backlog, MP3 restored')
PY
cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
M6=1 REUSE=$W OUT=/mnt/e/temp/claude/s/601345956270/scratchpad/out20 bash build-allinone.sh 2>&1 | grep -E 'error|warning|test_recovery|Muse-Plus2|FAILED' | grep -v "^warning: the following" | cut -c1-220 | head -20
