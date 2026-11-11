# Real-time Assistant (realTimeTransLLM)

A Flask web app that listens to your microphone, transcribes speech in real time, and passes each transcribed segment to an OpenAI model guided by a selectable "use case" prompt — for example a live translator, a customer-care helper, or a sales assistant. Transcriptions and model replies stream back to the browser over Socket.IO.

## How it works

1. The browser captures microphone audio with `MediaRecorder` and checks for silence every 200 ms, so only segments that contain sound are sent.
2. Each segment is sent to the server over Socket.IO (`audio_data`) and saved as `client_audio.wav`.
3. The server transcribes it with **`gpt-4o-transcribe`**, using the selected language as a hint.
4. The transcription is sent to **`gpt-4o-mini`** with the system prompt from `prompts/<use case>.txt`.
5. The transcription (`transcription`) and the model reply (`gpt_response`, rendered as Markdown) are pushed to the page.

## Features

- Live transcription with start, pause and resume controls
- Selectable transcription language (Italian, English, Spanish in the UI)
- Selectable use case, loaded from the `.txt` files in `prompts/`
- Chat history shown in a single panel
- Light/dark theme for the reply panel

## Requirements

- Python 3.9+
- An OpenAI API key with access to `gpt-4o-transcribe` and `gpt-4o-mini`
- A modern browser with microphone access (Chrome, Edge or Firefox)

## Setup

```bash
git clone https://github.com/charles-ike-dev/realtime-voice-assistant.git
cd realTimeTransLLM

python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

Create a `.env` file in the project root:

```env
OPENAI_API_KEY=sk-...
```

`.env` is already listed in `.gitignore`, so the key is not committed.

## Run

```bash
python main.py
```

Open http://127.0.0.1:5000, allow microphone access, choose a language and a use case, then click the microphone button.

## Project structure

```
main.py            Main app: Flask + Socket.IO server, transcription and LLM calls
main_speech.py     Experimental: Whisper + GPT-4 with spoken replies via OpenAI TTS
main_talk.py       Experimental: Whisper + GPT-4o with spoken replies via ElevenLabs
prompts/           System prompts, one per use case (file name = use case name)
templates/         index.html (UI)
static/js/         script.js (recording, silence detection, Socket.IO client)
static/css/        Tailwind output and custom styles
static/images/     Icons and logos
```

## Adding a use case

Add a UTF-8 `.txt` file to `prompts/` containing the system prompt. It appears in the use-case dropdown automatically (the list comes from `GET /get_prompts`). For example, `prompts/traduttore.txt` sets the model up as an Italian ↔ English translator.

## Experimental scripts

`main_speech.py` and `main_talk.py` are older variants that also speak the reply. They are not wired to the current front end and need extra setup:

- `main_talk.py` needs `pip install requests`, `ELEVENLABS_API_KEY` (and optionally `ELEVENLABS_VOICE_ID`) in `.env`, and a `prompt.txt` file in the project root.
- `main_speech.py` sends `gpt_response` as an object (`{text, audio}`), while `static/js/script.js` expects a string.

## Known limitations

- Language, use case and the pending transcription are stored in global variables, so all connected clients share them. The app is meant for one user at a time.
- Every segment is treated as a complete sentence (`is_sentence_complete` always returns `True`), so each one is sent to the model as soon as it is transcribed.
- The server runs with `debug=True`. Turn this off before exposing it beyond localhost.
