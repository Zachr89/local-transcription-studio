"""Data models for transcription studio."""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel


class TranscriptionSegment(BaseModel):
    """Single transcription segment with timing."""
    start: float
    end: float
    text: str
    speaker: Optional[str] = None


class TranscriptionResult(BaseModel):
    """Complete transcription result."""
    text: str
    language: str
    duration: float
    segments: List[Dict[str, Any]]
    model_used: str


class TranscriptionJob(BaseModel):
    """Transcription job tracking."""
    job_id: str
    filename: str
    file_path: str
    model: str
    language: Optional[str]
    diarization: bool
    status: str  # queued, processing, completed, failed
    result: Optional[TranscriptionResult] = None
    error: Optional[str] = None
    created_at: datetime = datetime.now()
