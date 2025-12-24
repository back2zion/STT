"""Configuration module for the Datastreams STT system"""

import os
import logging
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Path configuration
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "app" / "static"
TEMPLATES_DIR = BASE_DIR / "app" / "templates"
MODELS_DIR = BASE_DIR / "app" / "models"
DATA_DIR = BASE_DIR / "data"
DOCS_DIR = DATA_DIR / "docs"
VECTOR_DB_DIR = DATA_DIR / "vector_db"
LOGS_DIR = BASE_DIR / "logs"

# Application configuration
APP_CONFIG = {
    "HOST": os.getenv("APP_HOST", "0.0.0.0"),
    "PORT": int(os.getenv("APP_PORT", 8000)),
    "DEBUG": os.getenv("DEBUG", "True").lower() in ("true", "1", "t"),
    "TITLE": "한국도로공사 STT 민원 시스템"
}

# Model configuration
MODEL_CONFIG = {
    "WHISPER_MODEL": os.getenv("WHISPER_MODEL", "large-v3"),
    "EMBEDDING_MODEL": os.getenv("EMBEDDING_MODEL", "BM-K/KoSentenceBERT-ETRI"),
    "DEVICE": os.getenv("DEVICE", "cuda" if os.environ.get("CUDA_VISIBLE_DEVICES") else "cpu"),
    "DIARIZATION_MODEL": "pyannote/speaker-diarization-3.1"
}

# Security configuration
SECURITY_CONFIG = {
    "MAX_FILE_SIZE": int(os.getenv("MAX_FILE_SIZE", 200 * 1024 * 1024)),  # 200MB
    "ALLOWED_EXTENSIONS": {".wav", ".mp3", ".m4a", ".flac", ".webm", ".ogg", ".aac"},
    "ALLOWED_MIME_TYPES": {
        "audio/wav", "audio/mpeg", "audio/mp4", "audio/flac", "audio/webm", 
        "audio/x-wav", "audio/x-m4a", "audio/x-mp3", "audio/ogg", "audio/aac"
    }
}

# Logging configuration
LOG_CONFIG = {
    "LEVEL": getattr(logging, os.getenv("LOG_LEVEL", "INFO")),
    "FILE": os.getenv("LOG_FILE", "logs/app.log"),
    "FORMAT": "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
}

def setup_logging():
    """Set up application logging"""
    LOGS_DIR.mkdir(exist_ok=True)
    
    logging.basicConfig(
        level=LOG_CONFIG["LEVEL"],
        format=LOG_CONFIG["FORMAT"],
        handlers=[
            logging.FileHandler(LOG_CONFIG["FILE"]),
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    # Set third-party library log levels
    logging.getLogger("transformers").setLevel(logging.WARNING)
    logging.getLogger("torch").setLevel(logging.WARNING)
    logging.getLogger("pyannote").setLevel(logging.WARNING)

def create_directories():
    """Create necessary directories"""
    for directory in [STATIC_DIR, TEMPLATES_DIR, MODELS_DIR, DATA_DIR, DOCS_DIR, VECTOR_DB_DIR, LOGS_DIR]:
        directory.mkdir(parents=True, exist_ok=True)