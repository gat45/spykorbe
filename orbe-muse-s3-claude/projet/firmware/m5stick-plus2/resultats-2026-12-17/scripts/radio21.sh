W=/dev/shm/aio.xgGQq6
S=$W/build/sdkconfig
cp $W/sdkconfig.s20.keep $S
trap 'cp $W/sdkconfig.s20.keep $S && echo "workspace sdkconfig restored to s20"' EXIT
python3 - "$S" <<'PY'
import sys,re
p=sys.argv[1]; s=open(p).read()
rep={'CONFIG_ESP_WIFI_TASK_PINNED_TO_CORE_0=y':'# CONFIG_ESP_WIFI_TASK_PINNED_TO_CORE_0 is not set',
     '# CONFIG_ESP_WIFI_TASK_PINNED_TO_CORE_1 is not set':'CONFIG_ESP_WIFI_TASK_PINNED_TO_CORE_1=y',
     'CONFIG_ESP32_WIFI_TASK_PINNED_TO_CORE_0=y':'# CONFIG_ESP32_WIFI_TASK_PINNED_TO_CORE_0 is not set',
     '# CONFIG_ESP32_WIFI_TASK_PINNED_TO_CORE_1 is not set':'CONFIG_ESP32_WIFI_TASK_PINNED_TO_CORE_1=y'}
for a,b in rep.items():
    n=len(re.findall('^'+re.escape(a)+'$',s,flags=re.M)); assert n==1,(a,n)
    s=re.sub('^'+re.escape(a)+'$',b,s,flags=re.M)
open(p,'w').write(s); print('radio: Wi-Fi task on core 1')
PY
cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
M6=1 REUSE=$W OUT=/mnt/e/temp/claude/s/601345956270/scratchpad/out21 bash build-allinone.sh 2>&1 | grep -E 'error|CMake Error|test_recovery|Muse-Plus2|FAILED' | cut -c1-200 | head -20
grep -E "WIFI_TASK_PINNED_TO_CORE_[01]|LWIP_TCP_(SND_BUF|WND)_DEFAULT" /mnt/e/temp/claude/s/601345956270/scratchpad/out21/*.sdkconfig
