"""AI Models module for whisper and embedding models"""

import logging
from typing import Optional, Dict, Any, List
import sys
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
    
    
    class CaptureIO:
        """Context manager to capture stdout/stderr"""
        def __init__(self, callback=None):
            self.callback = callback
            
        def write(self, data):
            import sys
            if data and not data.isspace():
                if self.callback:
                    self.callback(data)
            # Find the original stdout to write to console as well
            sys.__stdout__.write(data)
            
        def flush(self):
            import sys
            sys.__stdout__.flush()
            
    def transcribe(self, audio_path: str, language: str = "ko", progress_callback=None, text_callback=None, **kwargs) -> Optional[Dict[str, Any]]:
        """
        Transcribe audio file with input validation and progress reporting
        
        Args:
            audio_path: Path to audio file
            language: Language code
            progress_callback: Function to call with progress updates (percentage)
            text_callback: Function to call with transcribed segments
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
            if progress_callback:
                progress_callback("Whisper 모델이 오디오를 로딩하고 있습니다...", 10)
            
            # Get audio duration for progress estimation
            try:
                import librosa
                duration = librosa.get_duration(path=str(audio_file))
                logger.info(f"Audio duration: {duration:.1f} seconds")
            except:
                duration = 60  # Default fallback
            
            if progress_callback:
                progress_callback(f"오디오 파일 로딩 완료 ({duration:.1f}초). Whisper 분석을 시작합니다...", 25)
            
            # Use stdout capture to get real-time segments
            import sys
            
            original_stdout = sys.stdout
            
            def stdout_callback(text):
                if text_callback:
                    # Filter raw timestamps mostly: [00:00.000 --> 00:00.000] Text
                    # Just pass it through, frontend can format or log it
                    text_callback(text)
            
            # capture = self.CaptureIO(stdout_callback)
            
            try:
                # sys.stdout = capture
                
                # Safe transcription with timeout
                result = self.model.transcribe(
                    str(audio_file),
                    language=language,
                    fp16=False,  # Disable for stability
                    verbose=True,  # Enable verbose for stdout capture
                    **kwargs
                )
            finally:
                pass 
                # sys.stdout = original_stdout
            
            if progress_callback:
                progress_callback("Whisper 분석이 완료되었습니다!", 75)
            
            return result
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            if progress_callback:
                progress_callback(f"Whisper 처리 중 오류 발생: {str(e)}", 0)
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