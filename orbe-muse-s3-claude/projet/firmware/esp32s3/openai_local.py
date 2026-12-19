"""Point the OpenAI voice mode (Amal97/muse-gadget-sdk) at a LOCAL OpenAI-compatible server.

Apply after the fork's diff, on a disposable SDK tree:  python3 openai_local.py <sdk>/esp32
- MUSE_OPENAI_BASE_URL (chat/completions) and MUSE_OPENAI_AUDIO_URL (audio/transcriptions,
  audio/speech): e.g. http://192.168.1.20:11434/v1 for Ollama and http://192.168.1.20:8000/v1
  for Speaches or LocalAI. Default stays https://api.openai.com/v1.
- The pinned OpenAI root certificate is kept for api.openai.com. A plain http:// URL on the
  LAN goes without TLS (audio, text and the key travel in clear on your network: use a
  dummy key for a local server). Any other https:// host is refused rather than unchecked.
- The mode is allowed on the Waveshare ESP32-S3-Touch-AMOLED-1.8 (same S3 + PSRAM family).
"""
from pathlib import Path
import sys

esp = Path(sys.argv[1]).resolve()
m = esp / 'components/muse'

def edit(path, old, new, count=1):
    text = path.read_text()
    assert text.count(old) == count, f'{path.name}: {old!r} found {text.count(old)}x'
    path.write_text(text.replace(old, new))

kc = m / 'Kconfig'
edit(kc, 'depends on SPIRAM && (MUSE_BOARD_WAVESHARE_S3_175C || MUSE_BOARD_WAVESHARE_S3_175)',
     'depends on SPIRAM && (MUSE_BOARD_WAVESHARE_S3_175C || MUSE_BOARD_WAVESHARE_S3_175 || MUSE_BOARD_WAVESHARE_S3_18)')
edit(kc, '    config MUSE_OPENAI_CHAT_MODEL\n', '''    config MUSE_OPENAI_BASE_URL
        string "Chat server base URL (OpenAI-compatible, ends in /v1)"
        depends on MUSE_OPENAI
        default "https://api.openai.com/v1"
        help
            chat/completions goes to this base. A local server such as Ollama
            (http://<pc>:11434/v1) or llama.cpp's llama-server works. http:// is
            for your own LAN only: no TLS there.

    config MUSE_OPENAI_AUDIO_URL
        string "Speech server base URL (transcription and voice, ends in /v1)"
        depends on MUSE_OPENAI
        default "https://api.openai.com/v1"
        help
            audio/transcriptions and audio/speech (response_format pcm, 24 kHz)
            go to this base: OpenAI, or a local Speaches / LocalAI server.

    config MUSE_OPENAI_CHAT_MODEL
''')

oa = m / 'muse_openai.c'
edit(oa, '    snprintf(url, sizeof(url), "https://api.openai.com/v1/%s", path);\n', '''    const char *base = strncmp(path, "audio/", 6) ? CONFIG_MUSE_OPENAI_BASE_URL : CONFIG_MUSE_OPENAI_AUDIO_URL;
    bool official = !strncmp(base, "https://api.openai.com/", 23);
    bool lan = !strncmp(base, "http://", 7);   /* openai_local.py: your own server */
    if (!official && !lan) {
        strlcpy(why, "SERVER URL MUST BE API.OPENAI.COM OR HTTP LAN", why_cap);
        return false;
    }
    snprintf(url, sizeof(url), "%s/%s", base, path);
''')
edit(oa, '        .cert_pem = openai_root_pem,\n', '        .cert_pem = official ? openai_root_pem : NULL,\n')
print('openai_local: base URLs for chat and audio, local http LAN servers, Waveshare S3 1.8 allowed')
