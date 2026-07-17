import os
import re
import time
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from math import log
from typing import Iterable

from dotenv import load_dotenv
from huggingface_hub import InferenceClient
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)


ENGLISH_LANGUAGES = ("en", "en-US", "en-GB", "en-CA", "en-AU")
TOKEN_RE = re.compile(r"[a-zA-Z0-9']+")
STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "has",
    "have",
    "he",
    "her",
    "his",
    "i",
    "in",
    "is",
    "it",
    "its",
    "of",
    "on",
    "or",
    "our",
    "she",
    "that",
    "the",
    "their",
    "they",
    "this",
    "to",
    "was",
    "we",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
    "you",
    "your",
}


class TranscriptUnavailable(Exception):
    pass


@dataclass(frozen=True)
class TranscriptSnippet:
    text: str
    start: float
    duration: float


@dataclass(frozen=True)
class TranscriptChunk:
    text: str
    start: float
    end: float


@dataclass(frozen=True)
class VideoIndex:
    video_id: str
    chunks: tuple[TranscriptChunk, ...]
    transcript_length: int
    duration_seconds: int
    created_at: float


def _snippet_value(snippet, name: str, default=None):
    if isinstance(snippet, dict):
        return snippet.get(name, default)
    return getattr(snippet, name, default)


def _tokenize(text: str) -> list[str]:
    return [
        token.lower()
        for token in TOKEN_RE.findall(text)
        if token.lower() not in STOP_WORDS and len(token) > 1
    ]


def _chunk_snippets(
    snippets: Iterable[TranscriptSnippet],
    *,
    max_chars: int = 1400,
    overlap_chars: int = 220,
) -> tuple[TranscriptChunk, ...]:
    chunks: list[TranscriptChunk] = []
    current: list[TranscriptSnippet] = []
    current_chars = 0

    for snippet in snippets:
        text = " ".join(snippet.text.split())
        if not text:
            continue

        if current and current_chars + len(text) > max_chars:
            chunks.append(_build_chunk(current))
            overlap: list[TranscriptSnippet] = []
            overlap_size = 0
            for item in reversed(current):
                overlap.insert(0, item)
                overlap_size += len(item.text)
                if overlap_size >= overlap_chars:
                    break
            current = overlap
            current_chars = sum(len(item.text) for item in current)

        current.append(TranscriptSnippet(text=text, start=snippet.start, duration=snippet.duration))
        current_chars += len(text)

    if current:
        chunks.append(_build_chunk(current))

    return tuple(chunks)


def _build_chunk(snippets: list[TranscriptSnippet]) -> TranscriptChunk:
    start = snippets[0].start
    end = snippets[-1].start + snippets[-1].duration
    text = " ".join(snippet.text for snippet in snippets)
    return TranscriptChunk(text=text, start=start, end=end)


def _format_timestamp(seconds: float) -> str:
    total_seconds = max(0, int(seconds))
    minutes, second = divmod(total_seconds, 60)
    hour, minute = divmod(minutes, 60)
    if hour:
        return f"{hour}:{minute:02d}:{second:02d}"
    return f"{minute}:{second:02d}"


class YouTubeChatbot:
    def __init__(self) -> None:
        load_dotenv()
        self.hf_token = os.getenv("HF_TOKEN")
        self.model = os.getenv("HF_MODEL", "deepseek-ai/DeepSeek-V4-Flash:novita")
        self.temperature = float(os.getenv("HF_TEMPERATURE", "0.2"))
        self.max_tokens = int(os.getenv("HF_MAX_TOKENS", "650"))
        self._client = InferenceClient(api_key=self.hf_token) if self.hf_token else None

    def get_status(self, video_id: str) -> dict:
        index = self.index_video(video_id)
        return {
            "available": True,
            "videoId": video_id,
            "chunkCount": len(index.chunks),
            "transcriptLength": index.transcript_length,
            "durationSeconds": index.duration_seconds,
        }

    @lru_cache(maxsize=24)
    def index_video(self, video_id: str) -> VideoIndex:
        snippets = self._fetch_english_transcript(video_id)
        chunks = _chunk_snippets(snippets)
        if not chunks:
            raise TranscriptUnavailable("No usable English caption text was found for this video.")

        transcript_length = sum(len(chunk.text) for chunk in chunks)
        duration = max(int(chunk.end) for chunk in chunks)
        return VideoIndex(
            video_id=video_id,
            chunks=chunks,
            transcript_length=transcript_length,
            duration_seconds=duration,
            created_at=time.time(),
        )

    def answer(self, video_id: str, question: str, history: list[dict] | None = None) -> dict:
        index = self.index_video(video_id)
        chunks = self._retrieve(index, question, limit=5)
        context = self._format_context(chunks)
        messages = self._build_messages(context, question, history or [])

        if not self._client:
            answer = (
                "HF_TOKEN is not configured, so I can only show the most relevant caption "
                "sections. Add HF_TOKEN to .env and restart the backend to enable answers."
            )
        else:
            completion = self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
            answer = completion.choices[0].message.content.strip()

        return {
            "answer": answer,
            "sources": [
                {
                    "start": int(chunk.start),
                    "end": int(chunk.end),
                    "label": _format_timestamp(chunk.start),
                    "text": chunk.text[:260].strip(),
                }
                for chunk in chunks[:3]
            ],
        }

    def _fetch_english_transcript(self, video_id: str) -> tuple[TranscriptSnippet, ...]:
        try:
            fetched = YouTubeTranscriptApi().fetch(video_id, languages=list(ENGLISH_LANGUAGES))
        except (NoTranscriptFound, TranscriptsDisabled, VideoUnavailable) as exc:
            raise TranscriptUnavailable(
                "This video does not have English captions available through YouTube."
            ) from exc
        except Exception as exc:
            raise TranscriptUnavailable(f"Could not retrieve captions for this video: {exc}") from exc

        snippets = tuple(
            TranscriptSnippet(
                text=str(_snippet_value(item, "text", "")),
                start=float(_snippet_value(item, "start", 0.0)),
                duration=float(_snippet_value(item, "duration", 0.0)),
            )
            for item in fetched
        )
        return snippets

    def _retrieve(self, index: VideoIndex, question: str, *, limit: int) -> list[TranscriptChunk]:
        query_terms = _tokenize(question)
        if not query_terms:
            return list(index.chunks[:limit])

        document_frequency = Counter()
        chunk_tokens: list[list[str]] = []
        for chunk in index.chunks:
            tokens = _tokenize(chunk.text)
            chunk_tokens.append(tokens)
            document_frequency.update(set(tokens))

        scored: list[tuple[float, TranscriptChunk]] = []
        total_docs = max(1, len(index.chunks))
        query_counts = Counter(query_terms)

        for chunk, tokens in zip(index.chunks, chunk_tokens):
            token_counts = Counter(tokens)
            score = 0.0
            for term, query_count in query_counts.items():
                if not token_counts[term]:
                    continue
                idf = log((total_docs + 1) / (document_frequency[term] + 1)) + 1
                score += query_count * token_counts[term] * idf
            if score:
                scored.append((score, chunk))

        if not scored:
            return list(index.chunks[:limit])

        scored.sort(key=lambda item: item[0], reverse=True)
        top = [chunk for _, chunk in scored[:limit]]
        return sorted(top, key=lambda chunk: chunk.start)

    def _format_context(self, chunks: list[TranscriptChunk]) -> str:
        return "\n\n".join(
            f"[{_format_timestamp(chunk.start)}-{_format_timestamp(chunk.end)}]\n{chunk.text}"
            for chunk in chunks
        )

    def _build_messages(self, context: str, question: str, history: list[dict]) -> list[dict]:
        clean_history = [
            {
                "role": item.get("role"),
                "content": str(item.get("content", ""))[:1200],
            }
            for item in history[-6:]
            if item.get("role") in {"user", "assistant"} and item.get("content")
        ]
        return [
            {
                "role": "system",
                "content": (
                    "You answer questions about a YouTube video using only the provided "
                    "English caption context. If the context does not contain the answer, "
                    "say that the video captions do not provide enough information. Be concise "
                    "and cite timestamps when useful."
                ),
            },
            *clean_history,
            {
                "role": "user",
                "content": f"Caption context:\n{context}\n\nQuestion: {question}",
            },
        ]
