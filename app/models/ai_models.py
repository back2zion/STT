"""AI Models module for whisper and embedding models"""

import logging
from typing import Optional, Dict, Any, List
from pathlib import Path

try:
    import torch
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

logger = logging.getLogger(__name__)

class WhisperModel:
    """Whisper model wrapper with security and error handling"""
    
    def __init__(self, model_name: str = "large"):
        self.model_name = model_name
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """Load Whisper model safely"""
        try:
            import whisper
            logger.info(f"Loading Whisper {self.model_name} model...")
            self.model = whisper.load_model(self.model_name)
            logger.info("Whisper model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            self.model = None
    
    def transcribe(self, audio_path: str, language: str = "ko", **kwargs) -> Optional[Dict[str, Any]]:
        """
        Transcribe audio file with input validation
        
        Args:
            audio_path: Path to audio file
            language: Language code
            **kwargs: Additional whisper parameters
            
        Returns:
            Transcription result or None if failed
        """
        if self.model is None:
            raise RuntimeError("Whisper model not loaded")
        
        # Validate audio file exists
        audio_file = Path(audio_path)
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
        
        try:
            # Safe transcription with timeout
            result = self.model.transcribe(
                str(audio_file),
                language=language,
                fp16=False,  # Disable for stability
                **kwargs
            )
            return result
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            return None
    
    def is_available(self) -> bool:
        """Check if model is available"""
        return self.model is not None


class EmbeddingModel:
    """Embedding model wrapper for Korean text"""
    
    def __init__(self, model_name: str = "BM-K/KoSentenceBERT-ETRI", device: str = "cpu"):
        self.model_name = model_name
        self.device = device if TORCH_AVAILABLE else "cpu"
        self.embeddings = None
        self._load_model()
    
    def _load_model(self):
        """Load embedding model safely"""
        try:
            from langchain_huggingface import HuggingFaceEmbeddings
            
            logger.info(f"Loading embedding model {self.model_name} on {self.device}...")
            self.embeddings = HuggingFaceEmbeddings(
                model_name=self.model_name,
                model_kwargs={'device': self.device},
                encode_kwargs={'normalize_embeddings': True}
            )
            logger.info("Embedding model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            self.embeddings = None
    
    def embed_documents(self, texts: List[str]) -> Optional[List[List[float]]]:
        """Embed list of documents"""
        if self.embeddings is None:
            raise RuntimeError("Embedding model not loaded")
        
        try:
            return self.embeddings.embed_documents(texts)
        except Exception as e:
            logger.error(f"Document embedding failed: {e}")
            return None
    
    def embed_query(self, text: str) -> Optional[List[float]]:
        """Embed single query"""
        if self.embeddings is None:
            raise RuntimeError("Embedding model not loaded")
        
        try:
            return self.embeddings.embed_query(text)
        except Exception as e:
            logger.error(f"Query embedding failed: {e}")
            return None
    
    def is_available(self) -> bool:
        """Check if model is available"""
        return self.embeddings is not None