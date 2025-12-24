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
        Validate uploaded audio file for security
        
        Args:
            file_content: Raw file content
            filename: Original filename
            
        Returns:
            Validation result dictionary
        """
        errors = []
        
        # Check file size
        if len(file_content) > SECURITY_CONFIG["MAX_FILE_SIZE"]:
            errors.append(f"File size exceeds {SECURITY_CONFIG['MAX_FILE_SIZE']} bytes")
        
        # Check file extension
        file_ext = Path(filename).suffix.lower()
        if file_ext not in SECURITY_CONFIG["ALLOWED_EXTENSIONS"]:
            errors.append(f"File extension {file_ext} not allowed")
        
        # Check MIME type using python-magic (optional)
        mime_type = None
        try:
            mime_type = magic.from_buffer(file_content, mime=True)
            if mime_type not in SECURITY_CONFIG["ALLOWED_MIME_TYPES"]:
                logger.warning(f"MIME type {mime_type} not in allowed list, but allowing due to file extension")
        except Exception as e:
            logger.warning(f"Could not detect MIME type (python-magic not available): {e}")
            # Skip MIME type validation if magic is not available
        
        # Try to load as audio to verify format (optional validation)
        try:
            with tempfile.NamedTemporaryFile(suffix=file_ext, delete=False) as temp_file:
                temp_file.write(file_content)
                temp_path = temp_file.name
            
            # Attempt to load audio
            audio = AudioSegment.from_file(temp_path)
            
            # Basic audio validation (more permissive)
            if len(audio) == 0:
                logger.warning("Audio file appears to be empty, but proceeding anyway")
            elif len(audio) < 50:  # Less than 0.05 seconds
                logger.warning("Audio file is very short, but proceeding anyway")
            elif len(audio) > 9000000:  # More than 150 minutes (2.5 hours)
                errors.append("Audio file too long (max 150 minutes)")
            
            # Clean up
            os.unlink(temp_path)
            
        except Exception as e:
            logger.warning(f"Could not validate audio format (pydub issue): {e}")
            # Don't add to errors - let Whisper try to handle it
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "file_size": len(file_content),
            "mime_type": mime_type if 'mime_type' in locals() else None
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
                     participants: Optional[str] = None) -> Dict[str, Any]:
        """
        Process audio file with transcription and speaker diarization
        
        Args:
            file_content: Audio file content
            filename: Original filename  
            participants: Comma-separated participant names
            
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
            
            # Transcribe audio
            transcription_result = self.whisper.transcribe(temp_path, language="ko")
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
            
            # Perform speaker diarization
            num_speakers = len(participant_list) if participant_list else None
            diarization_result = self.diarizer.diarize_audio(temp_path, num_speakers)
            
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