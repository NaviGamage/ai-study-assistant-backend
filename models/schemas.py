from pydantic import BaseModel
from typing import Optional
from datetime import datetime


# ── PDF ──────────────────────────────────────────────
class PDFUploadResponse(BaseModel):
    doc_id: str
    title: str
    page_count: int
    file_url: str
    message: str


class PDFDocument(BaseModel):
    doc_id: str
    title: str
    file_url: str
    page_count: int
    created_at: datetime
    has_summary: bool


# ── Summary ───────────────────────────────────────────
class SummaryRequest(BaseModel):
    doc_id: str


class SummaryResponse(BaseModel):
    doc_id: str
    summary: str
    key_points: list[str]


# ── Quiz ──────────────────────────────────────────────
class QuizRequest(BaseModel):
    doc_id: str
    num_questions: int = 5


class MCQQuestion(BaseModel):
    id: int
    question: str
    options: list[str]
    correct: str
    explanation: str


class QuizResponse(BaseModel):
    doc_id: str
    questions: list[MCQQuestion]
    total: int


class QuizResultRequest(BaseModel):
    doc_id: str
    score: int
    total: int
    time_taken_seconds: int


# ── Chat ──────────────────────────────────────────────
class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    doc_id: str
    message: str
    history: list[ChatMessage] = []


class ChatResponse(BaseModel):
    reply: str
    doc_id: str


# ── Auth ──────────────────────────────────────────────
class TokenVerifyRequest(BaseModel):
    id_token: str


class UserInfo(BaseModel):
    uid: str
    email: Optional[str] = None
    display_name: Optional[str] = None