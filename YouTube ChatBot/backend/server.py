from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.youtube_chatbot import TranscriptUnavailable, YouTubeChatbot


app = FastAPI(title="YouTube ChatBot API", version="1.0.0")
chatbot = YouTubeChatbot()

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"(chrome-extension://.*|http://localhost(:\d+)?|http://127\.0\.0\.1(:\d+)?|https://www\.youtube\.com)",
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    videoId: str = Field(..., min_length=6, max_length=32)
    question: str = Field(..., min_length=1, max_length=1200)
    history: list[ChatMessage] = Field(default_factory=list, max_length=12)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def root() -> dict:
    return {
        "ok": True,
        "message": "YouTube Caption Chat backend is running.",
        "health": "/health",
        "extension": "Load the extension folder in chrome://extensions.",
    }


@app.get("/api/videos/{video_id}/status")
def video_status(video_id: str) -> dict:
    try:
        return chatbot.get_status(video_id)
    except TranscriptUnavailable as exc:
        return {"available": False, "videoId": video_id, "reason": str(exc)}


@app.post("/api/chat")
def chat(request: ChatRequest) -> dict:
    try:
        return chatbot.answer(
            request.videoId,
            request.question.strip(),
            [message.dict() for message in request.history],
        )
    except TranscriptUnavailable as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Chat request failed: {exc}") from exc
