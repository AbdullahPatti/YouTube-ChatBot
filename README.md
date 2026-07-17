# YouTube Caption Chat 🎬💬

A Chrome extension plus local Python backend that lets you ask questions about the English captions of the YouTube video you are watching.

Instead of scrubbing through a long video manually, you can open a small chat panel on YouTube, ask for summaries, explanations, timestamps, or specific details, and get answers grounded in the video's caption text.

## What This Project Does 🚀

YouTube Caption Chat turns a captioned YouTube video into a searchable chat experience.

- 🧠 Answers questions using the video's English captions.
- 🔎 Finds relevant caption sections before asking the model to respond.
- ⏱️ Returns timestamped source snippets so you can jump back to the video.
- 🧩 Adds an `Ask captions` button directly on YouTube watch pages.
- 🖥️ Keeps the AI token and model calls inside a local Python backend, not browser code.
- 🛠️ Also supports a command-line chat mode for testing without Chrome.

## Why It Exists 🤔

Long videos often contain useful information, but finding one exact answer can be slow. This project helps you:

- summarize lectures, tutorials, podcasts, and interviews;
- ask follow-up questions about what was said;
- locate moments in the video using timestamps;
- avoid sending browser extension code your Hugging Face token;
- experiment with retrieval-augmented caption chat locally.

## How It Works ⚙️

1. The Chrome extension runs on YouTube watch pages.
2. It detects the current YouTube video ID.
3. It asks the local FastAPI backend whether English captions are available.
4. The backend fetches captions with `youtube-transcript-api`.
5. Captions are cleaned, split into overlapping chunks, and cached in memory.
6. When you ask a question, the backend retrieves the most relevant chunks with lightweight term scoring.
7. The selected caption context, question, and short chat history are sent to Hugging Face Inference.
8. The backend returns an answer plus timestamped source snippets.
9. The extension displays the response inside the YouTube page.

## Architecture 🧱

```text
YouTube page
  `-- Chrome extension content script
      |-- detects video ID
      |-- shows Ask captions panel
      `-- calls local API

Local FastAPI backend
  |-- fetches English captions
  |-- chunks and indexes transcript text
  |-- retrieves relevant caption sections
  `-- calls Hugging Face chat completion

Hugging Face Inference API
  `-- generates the final caption-grounded answer
```

## Project Structure 📁

```text
.
|-- backend/
|   |-- __init__.py
|   |-- server.py              # FastAPI API used by the extension
|   `-- youtube_chatbot.py     # Transcript retrieval, chunking, retrieval, and LLM calls
|-- frontend/
|   |-- manifest.json          # Chrome Manifest V3 extension config
|   |-- content.js             # Injects the YouTube chat button and panel
|   |-- content.css            # YouTube page chat UI styles
|   |-- popup.html             # Extension popup
|   |-- popup.js               # Backend/video status checks
|   |-- popup.css
|   |-- options.html           # Backend URL settings page
|   |-- options.js
|   `-- options.css
|-- youtube_chatbot.py         # Optional command-line chat entrypoint
|-- requirements.txt           # Python dependencies
|-- Youtube.ipynb              # Original notebook/prototype
|-- .env                       # Local environment variables, not for commits
`-- README.md
```

## Tech Stack 🧰

- 🐍 Python
- ⚡ FastAPI
- 🌐 Uvicorn
- 📺 `youtube-transcript-api`
- 🤗 `huggingface-hub`
- 🔐 `python-dotenv`
- 🧩 Chrome Extension Manifest V3
- 🟨 Plain JavaScript, HTML, and CSS

## Requirements ✅

- Python 3.10 or newer recommended
- Google Chrome or another Chromium browser that supports unpacked Manifest V3 extensions
- A Hugging Face access token for full AI answers
- A YouTube video with English captions available through YouTube transcript APIs

## Setup 🛠️

### 1. Install Python Dependencies

From the project root:

```powershell
python -m pip install -r requirements.txt
```

### 2. Configure Environment Variables

Create or update `.env` in the project root:

```env
HF_TOKEN=your_hugging_face_token_here
```

Optional model settings:

```env
HF_MODEL=deepseek-ai/DeepSeek-V4-Flash:novita
HF_TEMPERATURE=0.2
HF_MAX_TOKENS=650
```

Configuration reference:

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `HF_TOKEN` | Recommended | none | Hugging Face token used by the backend for model responses |
| `HF_MODEL` | No | `deepseek-ai/DeepSeek-V4-Flash:novita` | Chat completion model |
| `HF_TEMPERATURE` | No | `0.2` | Controls response randomness |
| `HF_MAX_TOKENS` | No | `650` | Maximum generated answer length |

If `HF_TOKEN` is missing, the backend still retrieves relevant caption sections, but it cannot generate full AI answers.

### 3. Start the Backend

```powershell
python -m uvicorn backend.server:app --host 127.0.0.1 --port 8765
```

Open this URL to confirm it is running:

```text
http://127.0.0.1:8765/health
```

Expected response:

```json
{"ok":true}
```

### 4. Load the Chrome Extension

1. Open `chrome://extensions`.
2. Enable **Developer mode**.
3. Click **Load unpacked**.
4. Select the `frontend` folder.
5. Make sure Chrome loads `frontend/manifest.json`.

### 5. Use It on YouTube

1. Open a YouTube video with English captions.
2. Refresh the tab if it was already open before loading the extension.
3. Wait for the `Ask captions` button to appear near the bottom-right of the page.
4. Click it and ask a question.
5. Use source links in answers to jump to timestamped video moments.

## Browser Extension Features 🧩

### YouTube Page Chat Panel

The content script adds:

- an `Ask captions` floating button;
- a `Caption Chat` panel;
- a textarea for questions;
- source links with timestamps;
- short conversation history for follow-up questions.

### Popup Status Check

The extension popup tells you whether:

- the backend is running;
- the current tab is a YouTube watch page;
- English captions are available for the current video.

### Options Page

The options page lets you change the backend API base URL.

Default:

```text
http://127.0.0.1:8765
```

Use this only if you run the backend on a different host or port.

## API Reference 🔌

The backend runs locally by default at:

```text
http://127.0.0.1:8765
```

### `GET /health`

Checks whether the backend is alive.

Response:

```json
{
  "ok": true
}
```

### `GET /`

Returns a simple backend status message and setup hint.

### `GET /api/videos/{video_id}/status`

Checks whether usable English captions are available for a video.

Example:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/api/videos/dQw4w9WgXcQ/status
```

Successful response:

```json
{
  "available": true,
  "videoId": "dQw4w9WgXcQ",
  "chunkCount": 12,
  "transcriptLength": 14230,
  "durationSeconds": 213
}
```

Unavailable response:

```json
{
  "available": false,
  "videoId": "dQw4w9WgXcQ",
  "reason": "This video does not have English captions available through YouTube."
}
```

### `POST /api/chat`

Asks a question about a video's captions.

Request body:

```json
{
  "videoId": "dQw4w9WgXcQ",
  "question": "What is the main point of this video?",
  "history": [
    {
      "role": "user",
      "content": "Summarize the video."
    },
    {
      "role": "assistant",
      "content": "The video discusses..."
    }
  ]
}
```

Response:

```json
{
  "answer": "The main point is...",
  "sources": [
    {
      "start": 42,
      "end": 91,
      "label": "0:42",
      "text": "Caption snippet..."
    }
  ]
}
```

## Command-Line Mode ⌨️

You can use the same backend logic without Chrome:

```powershell
python youtube_chatbot.py
```

You will be prompted for a YouTube video ID, then you can ask questions in the terminal.

## Example Questions 💡

- "Summarize this video in 5 bullet points."
- "What does the speaker say about installation?"
- "When do they explain the main problem?"
- "Give me the key timestamps."
- "What examples are mentioned?"
- "Does the video explain any limitations?"

## Privacy and Security 🔒

- The Hugging Face token stays in `.env` and is only read by the local backend.
- The browser extension calls your local backend; it does not contain the token.
- The backend sends selected caption context and your question to the configured Hugging Face model.
- Do not commit `.env` or share your token.

## Limitations ⚠️

- The project only uses English captions: `en`, `en-US`, `en-GB`, `en-CA`, and `en-AU`.
- Videos without available captions cannot be chatted with.
- Caption retrieval depends on what `youtube-transcript-api` can access.
- Answers are grounded in caption text only; visual content from the video is not analyzed.
- If captions are inaccurate, incomplete, or auto-generated poorly, answers may be affected.
- The transcript cache is in memory and resets when the backend restarts.

## Troubleshooting 🧯

### `Ask captions` Button Does Not Appear

- Confirm the backend is running on `http://127.0.0.1:8765`.
- Open the extension popup and check the status message.
- Refresh the YouTube tab after loading or reloading the extension.
- Make sure the page URL is a YouTube watch page like `https://www.youtube.com/watch?v=...`.
- Try a video that clearly has English captions.

### Backend Is Not Running

Start it again:

```powershell
python -m uvicorn backend.server:app --host 127.0.0.1 --port 8765
```

Then check:

```text
http://127.0.0.1:8765/health
```

### No English Captions Found

The video may have captions disabled, no English transcript, or a transcript unavailable to `youtube-transcript-api`. Try another video with English captions enabled.

### AI Answers Are Not Generated

Check that `.env` contains:

```env
HF_TOKEN=your_hugging_face_token_here
```

Then restart the backend so it reloads the environment variables.

### Chrome Extension Cannot Reach the Backend

- Confirm the options page API base URL is `http://127.0.0.1:8765`.
- Check that the backend terminal does not show errors.
- Reload the extension from `chrome://extensions`.
- Refresh the YouTube tab.

## Development Notes 🧪

- Backend CORS allows Chrome extension origins, local development origins, and YouTube.
- Chat requests accept up to 1,200 characters per question.
- The backend keeps only the most recent short chat history when building prompts.
- Video indexes are cached with `lru_cache(maxsize=24)`.
- Retrieved source snippets are truncated before being returned to the extension UI.

## Future Improvements 🌱

- Support more caption languages.
- Add transcript export.
- Add richer summary modes.
- Package the backend startup into a single launcher.
- Add automated tests for API behavior and transcript chunking.
- Add extension icons and store-ready packaging.

## License 📄

No license file is currently included. Add a license before publishing or distributing this project.
