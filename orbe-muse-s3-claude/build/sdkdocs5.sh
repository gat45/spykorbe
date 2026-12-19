cd /dev/shm/aio.ryVa8x/aio/esp32
sed -n '860,905p' components/muse/Kconfig | grep -v '^\s*$'
echo ----; sed -n '118,130p' main/Kconfig.projbuild
echo ----; ls components/muse | grep -iE 'voice|realtime|noise|ws|session|vm' 
