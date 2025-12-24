"""Test configuration and fixtures"""

import pytest
import tempfile
import os
from pathlib import Path
from unittest.mock import Mock, patch

@pytest.fixture
def sample_audio_data():
    """Sample audio file data for testing"""
    # Create a minimal WAV header for testing
    wav_header = (
        b'RIFF' +              # ChunkID
        b'\x24\x00\x00\x00' +  # ChunkSize (36 bytes)
        b'WAVE' +              # Format
        b'fmt ' +              # Subchunk1ID
        b'\x10\x00\x00\x00' +  # Subchunk1Size (16 bytes)
        b'\x01\x00' +          # AudioFormat (PCM)
        b'\x01\x00' +          # NumChannels (1)
        b'\x44\xAC\x00\x00' +  # SampleRate (44100)
        b'\x44\xAC\x00\x00' +  # ByteRate
        b'\x01\x00' +          # BlockAlign
        b'\x08\x00' +          # BitsPerSample (8)
        b'data' +              # Subchunk2ID
        b'\x00\x00\x00\x00'    # Subchunk2Size (0 - empty)
    )
    # Add some sample audio data
    sample_data = b'\x80' * 1000  # 1000 bytes of silence
    return wav_header + sample_data

@pytest.fixture
def sample_korean_text():
    """Sample Korean text for testing"""
    return "안녕하세요. 데이터스트림즈 STT 시스템입니다. 무엇을 도와드릴까요?"

@pytest.fixture
def temp_directory():
    """Temporary directory for test files"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)

@pytest.fixture
def mock_whisper_model():
    """Mock Whisper model for testing"""
    mock = Mock()
    mock.transcribe.return_value = {
        "text": "안녕하세요. 테스트 음성입니다.",
        "segments": [],
        "language": "ko"
    }
    return mock

@pytest.fixture
def mock_embedding_model():
    """Mock embedding model for testing"""
    mock = Mock()
    mock.embed_documents.return_value = [[0.1, 0.2, 0.3] * 100] * 3
    mock.embed_query.return_value = [0.1, 0.2, 0.3] * 100
    return mock

@pytest.fixture
def mock_diarization_pipeline():
    """Mock speaker diarization pipeline"""
    mock = Mock()
    # Mock diarization result
    mock_result = Mock()
    mock_result.itertracks.return_value = [
        (Mock(start=0.0, end=5.0), None, 'speaker_0'),
        (Mock(start=5.0, end=10.0), None, 'speaker_1'),
    ]
    mock.return_value = mock_result
    return mock

@pytest.fixture(autouse=True)
def mock_environment_variables():
    """Mock environment variables for testing"""
    env_vars = {
        'APP_HOST': '127.0.0.1',
        'APP_PORT': '8000',
        'DEBUG': 'True',
        'WHISPER_MODEL': 'tiny',
        'DEVICE': 'cpu',
        'LOG_LEVEL': 'DEBUG',
        'MAX_FILE_SIZE': '10485760',  # 10MB
    }
    
    with patch.dict(os.environ, env_vars):
        yield env_vars

@pytest.fixture
def client():
    """FastAPI test client"""
    from fastapi.testclient import TestClient
    from app_new import app
    
    return TestClient(app)