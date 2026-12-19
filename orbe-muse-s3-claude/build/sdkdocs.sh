cd /dev/shm/aio.ryVa8x
ls; find . -maxdepth 2 -iname '*.md' | grep -v managed_components | head -20
echo ---; grep -rniE 'phone (speaker|audio)|play(s|ed)? (on|through) the phone|audio_out|downlink|tts|llm|endpoint|base_url|server_url|wss?://|https://[a-z.]*meta' --include=*.md --include=Kconfig* . 2>/dev/null | grep -v managed_components | cut -c1-220 | head -40
