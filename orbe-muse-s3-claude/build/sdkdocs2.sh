cd /dev/shm/aio.ryVa8x/aio
sed -n '425,442p' xplat/mg_link_setup/INTEGRATION.md
echo ----; sed -n '172,180p;245,252p' xplat/mg_link_setup/README.md
echo ----; grep -rn 'MGLS_CUSTOM_SERVER_HOSTS\|CUSTOM_SERVER' --include=*.c --include=*.h --include=*.txt --include=Kconfig* --include=*.cmake --include=*.py . | grep -v managed_components | cut -c1-200 | head -15
echo ----; grep -rlnE 'realtime|REALTIME_VOICE' --include=Kconfig* . | head; grep -rnE 'config MUSE_REALTIME_VOICE' -A8 --include=Kconfig* . | head -12
