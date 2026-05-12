"""Transcription engine using Whisper and Pyannote."""

import torch
import whisper
from typing import Optional, Dict, Any
from pathlib import Path

from .models import TranscriptionResult


class TranscriptionEngine:
    """Handles audio transcription using local Whisper models."""
    
    def __init__(self):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.models = {}  # Cache loaded models
        print(f"Transcription engine initialized on device: {self.device}")
    
    def _load_model(self, model_size: str = "base"):
        """Load Whisper model (with caching)."""
        if model_size not in self.models:
            print(f"Loading Whisper {model_size} model...")
            self.models[model_size] = whisper.load_model(model_size, device=self.device)
        return self.models[model_size]
    
    def transcribe(
        self,
        audio_path: str,
        model_size: str = "base",
        language: Optional[str] = None,
        enable_diarization: bool = False
    ) -> TranscriptionResult:
        """
        Transcribe audio file.
        
        Args:
            audio_path: Path to audio/video file
            model_size: Whisper model size (tiny, base, small, medium, large)
            language: Language code (None for auto-detect)
            enable_diarization: Enable speaker diarization (requires pyannote)
        
        Returns:
            TranscriptionResult with text, segments, and metadata
        """
        model = self._load_model(model_size)
        
        # Transcribe with Whisper
        result = model.transcribe(
            audio_path,
            language=language,
            task="transcribe",
            verbose=False
        )
        
        segments = result["segments"]
        
        # Add speaker diarization if requested
        if enable_diarization:
            segments = self._add_speaker_labels(audio_path, segments)
        
        return TranscriptionResult(
            text=result["text"],
            language=result["language"],
            duration=segments[-1]["end"] if segments else 0,
            segments=segments,
            model_used=model_size
        )
    
    def _add_speaker_labels(self, audio_path: str, segments: list) -> list:
        """
        Add speaker labels to segments using pyannote.audio.
        
        Note: Requires HuggingFace token for pyannote models.
        This is a simplified version - production would need proper diarization pipeline.
        """
        try:
            from pyannote.audio import Pipeline
            
            # Load diarization pipeline
            # Requires: export HF_AUTH_TOKEN="your_token"
            pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-3.1",
                use_auth_token=True
            )
            
            # Run diarization
            diarization = pipeline(audio_path)
            
            # Map speakers to segments
            for segment in segments:
                start, end = segment["start"], segment["end"]
                mid_point = (start + end) / 2
                
                # Find speaker at segment midpoint
                speaker = None
                for turn, _, spk in diarization.itertracks(yield_label=True):
                    if turn.start <= mid_point <= turn.end:
                        speaker = spk
                        break
                
                segment["speaker"] = speaker or "Unknown"
        
        except Exception as e:
            print(f"Diarization failed: {e}")
            # Fall back to no speaker labels
            for segment in segments:
                segment["speaker"] = None
        
        return segments
