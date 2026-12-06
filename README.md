# J.A.R.V.I.S. — Local Iron Man Assistant

A local, Iron-Man-style J.A.R.V.I.S. HUD that runs entirely on your own machine:
chat with an LLM, hear replies spoken aloud, and watch live GPU status —
all behind a single-page arc-reactor interface served from `127.0.0.1` only.
Open `http://127.0.0.1:8765` after starting the server.

## What it does

- **Arc-reactor HUD** (`index.html`, single file, no build step): rotating SVG
  reactor, live voice waveform (Web Audio API), chat panel, quick-command chips.
- **Chat** (`POST /api/chat`): proxies your message to an OpenAI-compatible
  chat-completions endpoint. The assistant answers in Chinese, calls you
  "先生" (Sir), and keeps a calm, concise, British-butler tone.
- **Voice** (`GET /api/tts?text=...`): Edge TTS (`zh-CN-YunyangNeural`)
  reads replies aloud; the waveform animates from the real audio. Mic input
  uses the browser's built-in Web Speech API (Chrome).
- **Live status** (`GET /api/status`, polled every 2 s): GPU name, utilization,
  temperature and VRAM via `nvidia-smi`, plus the active model and clock.
  On machines without an NVIDIA GPU it degrades gracefully to "未知".

## Requirements

- Python 3.12
- `pip install edge-tts`
- An API key for any OpenAI-compatible chat-completions endpoint
- Chrome for microphone input; Windows + NVIDIA GPU optional

## Quick start

```bash
# 1. Create your config (never commit the real one)
copy config.example.json config.json   # Windows
# cp config.example.json config.json  # macOS / Linux

# 2. Fill in config.json: your api_key, base_url and model
# 3. Install the only dependency
pip install edge-tts

# 4. Start the server (tries ports 8765–8768, writes the chosen one to port.txt)
python server.py
# or double-click start-jarvis.bat on Windows

# 5. Open http://127.0.0.1:8765
```

## Configuration

`config.json` (see `config.example.json`):

```json
{
  "api_key": "YOUR_API_KEY",
  "base_url": "https://gateway.opensubs.site/v1",
  "model": "gpt-6.2-sol"
}
```

`base_url` / `model` point at any OpenAI-compatible endpoint — replace them
with your own provider. The key is read from local `config.json` only; it is
never printed, never written to logs, and `config.json` is git-ignored.

## Endpoints

| Method | Path | Description |
| ------ | ---- | ----------- |
| `GET`  | `/`, `/index.html` | The HUD |
| `GET`  | `/api/status` | GPU + model + time, JSON |
| `GET`  | `/api/tts?text=...` | Edge TTS audio (MP3, max 600 chars) |
| `POST` | `/api/chat` | `{"message": "..."}` → `{"reply": "..."}` |

## Project layout

| File | Description |
| ---- | ----------- |
| `server.py` | The whole backend: static HUD + chat proxy + TTS + status. Python standard library + `edge-tts` only. Binds `127.0.0.1`, never the public network. |
| `index.html` | The HUD: reactor, waveform, chat, mic, status bar. |
| `start-jarvis.bat` | One-click start on Windows (uses the author's portable Python path — edit it to point at your `python.exe`). |
| `test-jarvis.py` / `test-jarvis.bat` | Smoke test for chat / TTS / index; writes `test-log.txt`. |
| `setup_key.py` / `setup_key.bat` | Optional migration helper: extracts an API key from a local `llm.py` (`LLM_PROVIDERS["opensubs"]`) into `config.json`. Only useful if you already have such a file. |

## Notes

- **Localhost only by design.** The server binds `127.0.0.1`; nothing is
  exposed to the LAN or the internet.
- The `.bat` launchers reference the author's portable Python
  (`D:\LiveTalking\python312\python.exe`); point them at your own Python 3.12
  if yours lives elsewhere.
- Built as a personal desktop assistant; the HUD text is Chinese-first.
