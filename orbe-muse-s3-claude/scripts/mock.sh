cd /home/videl/spykorbe-s3/muse
ls tools 2>/dev/null | head -30
grep -rln -i -E "fake.?(vm|server|hatch)|mock.?(vm|server)|local.?vm|api_url" --include=*.py --include=*.md . 2>/dev/null | grep -v build | head -20
grep -rn -E "CONFIG_.*(API_URL|HATCH|VM_HOST|NOISE_HOST)" esp32/main/Kconfig* esp32/components/*/Kconfig* 2>/dev/null | head
