"""Tests for transcription engine."""

import pytest
from pathlib import Path
from local_transcription_studio.transcriber import TranscriptionEngine


@pytest.fixture
def engine():
    """Create transcription engine instance."""
    return TranscriptionEngine()


def test_engine_initialization(engine):
    """Test engine initializes correctly."""
    assert engine is not None
    assert engine.device in ["cuda", "cpu"]
    assert engine.models == {}


def test_model_loading(engine):
    """Test model loading and caching."""
    model = engine._load_model("base")
    assert model is not None
    assert "base" in engine.models
    
    # Test caching
    model2 = engine._load_model("base")
    assert model2 is model  # Same object


@pytest.mark.skipif(not Path("test_audio.wav").exists(), reason="Test audio file not found")
def test_transcription(engine):
    """Test basic transcription."""
    result = engine.transcribe(
        audio_path="test_audio.wav",
        model_size="tiny",
        language="en"
    )
    
    assert result.text is not None
    assert len(result.text) > 0
    assert result.language == "en"
    assert result.model_used == "tiny"
    assert len(result.segments) > 0
