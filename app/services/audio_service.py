"""Audio processing service with security validations"""

import os
import tempfile
import logging
import magic
from pathlib import Path
from typing import Optional, Dict, Any, BinaryIO
from pydub import AudioSegment

from ..config import SECURITY_CONFIG
from ..models.ai_models import WhisperModel
from ..models.speaker_diarization import SpeakerDiarization

logger = logging.getLogger(__name__)

class AudioService:
    """Secure audio processing service"""
    
    def __init__(self, whisper_model: str = "large"):
        self.whisper = WhisperModel(whisper_model)
        self.diarizer = SpeakerDiarization()
    
    def validate_audio_file(self, file_content: bytes, filename: str) -> Dict[str, Any]:
        """
        Minimal audio file validation - very permissive
        
        Args:
            file_content: Raw file content
            filename: Original filename
            
        Returns:
            Validation result dictionary
        """
        errors = []
        
        # Only check if file is completely empty
        if len(file_content) == 0:
            errors.append("File is empty")
        
        # Very basic file size check (500MB max)
        if len(file_content) > 500 * 1024 * 1024:
            errors.append("File too large (max 500MB)")
        
        # Log file info but don't reject
        file_ext = Path(filename).suffix.lower()
        logger.info(f"Processing file: {filename} ({len(file_content)} bytes, ext: {file_ext})")
        
        # Try to detect MIME type for logging only
        mime_type = None
        try:
            mime_type = magic.from_buffer(file_content, mime=True)
            logger.info(f"Detected MIME type: {mime_type}")
        except Exception as e:
            logger.info(f"Could not detect MIME type: {e}")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "file_size": len(file_content),
            "mime_type": mime_type
        }
    
    def create_temp_file(self, file_content: bytes, suffix: str = ".wav") -> str:
        """
        Create secure temporary file
        
        Args:
            file_content: File content bytes
            suffix: File extension
            
        Returns:
            Path to temporary file
        """
        temp_file = tempfile.NamedTemporaryFile(
            delete=False, 
            suffix=suffix,
            dir=tempfile.gettempdir()
        )
        
        try:
            temp_file.write(file_content)
            temp_file.flush()
            os.fsync(temp_file.fileno())  # Ensure write to disk
            return temp_file.name
        finally:
            temp_file.close()
    
    def cleanup_temp_file(self, file_path: str):
        """Safely cleanup temporary file"""
        try:
            if os.path.exists(file_path):
                os.unlink(file_path)
                logger.debug(f"Cleaned up temporary file: {file_path}")
        except Exception as e:
            logger.warning(f"Failed to cleanup temp file {file_path}: {e}")
    
    def process_audio(self, file_content: bytes, filename: str, 
                     participants: Optional[str] = None, progress_callback=None, text_callback=None) -> Dict[str, Any]:
        """
        Process audio file with transcription and speaker diarization
        
        Args:
            file_content: Audio file content
            filename: Original filename  
            participants: Comma-separated participant names
            progress_callback: Callback for general progress
            text_callback: Callback for real-time text segments
            
        Returns:
            Processing results
        """
        # Validate file first
        validation = self.validate_audio_file(file_content, filename)
        if not validation["valid"]:
            return {
                "success": False,
                "error": "File validation failed",
                "errors": validation["errors"]
            }
        
        temp_path = None
        try:
            # Create temporary file
            file_ext = Path(filename).suffix.lower()
            temp_path = self.create_temp_file(file_content, file_ext)
            
            logger.info(f"Processing audio file: {filename} ({len(file_content)} bytes)")
            
            if progress_callback:
                progress_callback("파일 업로드 완료. Whisper 분석을 시작합니다...", 15)
            
            # Transcribe audio with progress reporting
            def sync_progress_callback(message, progress):
                if progress_callback:
                    progress_callback(message, progress)
            
            transcription_result = self.whisper.transcribe(
                temp_path, 
                language="ko", 
                progress_callback=sync_progress_callback,
                text_callback=text_callback
            )
            if not transcription_result:
                return {
                    "success": False,
                    "error": "Audio transcription failed"
                }
            
            transcription = transcription_result.get("text", "")
            
            # Parse participants
            participant_list = []
            if participants:
                participant_list = [p.strip() for p in participants.split(",") if p.strip()]
            
            if progress_callback:
                progress_callback("화자 분리 분석을 시작합니다...", 80)
            
            # Perform speaker diarization
            num_speakers = len(participant_list) if participant_list else None
            diarization_result = self.diarizer.diarize_audio(temp_path, num_speakers)
            
            if progress_callback:
                progress_callback("분석이 거의 완료되었습니다...", 95)
            
            # Map speakers to participant names if provided
            speakers = diarization_result.get("speakers", [])
            if participant_list and len(speakers) <= len(participant_list):
                for i, speaker in enumerate(speakers):
                    if i < len(participant_list):
                        speaker["name"] = participant_list[i]
            
            return {
                "success": True,
                "transcription": transcription,
                "speakers": speakers,
                "num_speakers": diarization_result.get("num_speakers", 0),
                "diarization_method": diarization_result.get("method", "unknown"),
                "duration": self._estimate_duration(transcription),
                "word_count": len(transcription.split()) if transcription else 0
            }
            
        except Exception as e:
            logger.error(f"Audio processing failed: {e}")
            return {
                "success": False,
                "error": f"Audio processing failed: {str(e)}"
            }
        
        finally:
            if temp_path:
                self.cleanup_temp_file(temp_path)
    
    def _estimate_duration(self, transcription: str) -> str:
        """Estimate speaking duration from transcription length"""
        if not transcription:
            return "0분"
        
        # Korean average: 200-250 characters per minute
        chars_per_minute = 225
        estimated_minutes = len(transcription) // chars_per_minute
        
        hours = estimated_minutes // 60
        minutes = estimated_minutes % 60
        
        if hours > 0:
            return f"{hours}시간 {minutes}분"
        else:
            return f"{minutes}분"
    
    def is_ready(self) -> Dict[str, bool]:
        """Check if all audio processing components are ready"""
        return {
            "whisper_available": self.whisper.is_available(),
            "diarizer_available": self.diarizer.is_available()
        }

    def transcribe_stream(self, audio_bytes: bytes) -> Optional[str]:
        """
        Transcribe a stream of audio bytes
        
        Args:
            audio_bytes: Raw audio data
            
        Returns:
            Transcribed text or None
        """
        if not audio_bytes or len(audio_bytes) < 1000:  # Skip if too small
            return None
            
        temp_path = None
        try:
            # Create temp file for the chunk
            # Note: We assume the client sends valid audio data (e.g. webm/wav)
            # that ffmpeg (used by whisper) can detect
            temp_path = self.create_temp_file(audio_bytes, suffix=".webm")
            
            # Transcribe without progress callback for speed
            result = self.whisper.transcribe(
                temp_path, 
                language="ko", 
                beam_size=1,        # Faster decoding
                best_of=1,          # Faster decoding
                temperature=0.0,    # Deterministic
                condition_on_previous_text=False # Independent chunks
            )
            
            if result and result.get("text"):
                return result["text"].strip()
            return None
            
        except Exception as e:
            logger.error(f"Stream transcription error: {e}")
            return None
        finally:
            if temp_path:
                self.cleanup_temp_file(temp_path)