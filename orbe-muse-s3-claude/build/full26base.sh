cd /mnt/h/memllm/muse-spyke-orbe-claude/firmware/m5stick-plus2
O=/mnt/h/memllm/.wsl-tmp/out26base
PLUS2_LOCAL_AUDIO=1 M6=1 OUT=$O bash build-allinone.sh > /mnt/h/memllm/.wsl-tmp/build26base.log 2>&1
echo "exit=$?"
grep -E "Workspace|test_recovery|plus2_m6: (Orbe|SBC)|error|FAILED" /mnt/h/memllm/.wsl-tmp/build26base.log | cut -c1-200 | tail -12
ls -la $O 2>&1 | tail -4
