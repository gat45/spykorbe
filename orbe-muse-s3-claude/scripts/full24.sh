cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
M6=1 OUT=/mnt/e/temp/claude/s/601345956270/scratchpad/outbase bash build-allinone.sh > /mnt/e/temp/claude/s/601345956270/scratchpad/buildbase.log 2>&1
echo "exit=$?"; grep -E "Workspace|test_recovery|sha256|Muse-Plus2|error" /mnt/e/temp/claude/s/601345956270/scratchpad/buildbase.log | tail -8
