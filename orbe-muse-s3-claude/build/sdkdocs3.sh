cd /dev/shm/aio.ryVa8x/aio
grep -v '^\s*$' esp32/components/muse/muse_server_hosts.h | grep -v '^ \*\|^/\*' | head -25
echo ----; grep -rn 'CUSTOM_SERVER_HOSTS\|custom_server' esp32 --include=Kconfig* --include=*.h | head -8
echo ----; ls linux; grep -rliE 'fake.?server|mock.?server|local.?server|stub.?server|ollama|openai|llama' --include=*.py --include=*.md --include=*.c . | grep -v 'skills/' | head -15
