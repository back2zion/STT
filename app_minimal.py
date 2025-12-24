"""
Minimal working version of the Datastreams STT System
- Basic audio upload and processing
- Simple speaker diarization fallback
- No heavy ML dependencies required initially
"""

import os
import tempfile
import logging
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, Request, File, UploadFile, Form, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Directory setup
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "app" / "static"
TEMPLATES_DIR = BASE_DIR / "app" / "templates"
MODELS_DIR = BASE_DIR / "app" / "models"

# Create directories
for directory in [STATIC_DIR, TEMPLATES_DIR, MODELS_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# FastAPI app
app = FastAPI(title="한국도로공사 STT 시스템 (Minimal)")

# Static files and templates
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Simple audio processing service
class SimpleAudioService:
    """Minimal audio processing without heavy dependencies"""
    
    def __init__(self):
        self.whisper_available = False
        try:
            import whisper
            self.whisper_model = whisper.load_model("tiny")  # Smallest model
            self.whisper_available = True
            logger.info("Whisper model loaded successfully")
        except Exception as e:
            logger.warning(f"Whisper not available: {e}")
    
    def validate_file(self, file_content: bytes, filename: str) -> dict:
        """Basic file validation"""
        errors = []
        
        # Size check (10MB max)
        max_size = 10 * 1024 * 1024
        if len(file_content) > max_size:
            errors.append(f"File too large: {len(file_content)} bytes")
        
        if len(file_content) < 100:
            errors.append("File too small")
        
        # Extension check
        allowed_extensions = {'.wav', '.mp3', '.m4a', '.flac'}
        ext = Path(filename).suffix.lower()
        if ext not in allowed_extensions:
            errors.append(f"Extension {ext} not allowed")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors
        }
    
    def simple_transcribe(self, file_content: bytes, filename: str) -> str:
        """Simple transcription with fallback"""
        if not self.whisper_available:
            return "음성 인식 모델이 로드되지 않았습니다. (시뮬레이션 모드)"
        
        # Create temporary file
        with tempfile.NamedTemporaryFile(suffix=Path(filename).suffix, delete=False) as tmp:
            tmp.write(file_content)
            tmp_path = tmp.name
        
        try:
            result = self.whisper_model.transcribe(tmp_path, language="ko")
            return result.get('text', '인식 실패')
        except Exception as e:
            logger.error(f"Transcription error: {e}")
            return f"음성 인식 오류: {str(e)}"
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
    
    def simple_speaker_analysis(self, transcription: str, participants: str = "") -> list:
        """Simple speaker analysis without ML"""
        # Parse participants
        participant_list = []
        if participants:
            participant_list = [p.strip() for p in participants.split(",") if p.strip()]
        
        # Simple simulation based on text length
        text_length = len(transcription)
        if text_length == 0:
            return []
        
        # Create 2-3 speakers
        num_speakers = len(participant_list) if participant_list else 2
        num_speakers = min(num_speakers, 3)  # Max 3 speakers
        
        speakers = []
        remaining_percentage = 100.0
        
        for i in range(num_speakers):
            if i == num_speakers - 1:
                percentage = remaining_percentage
            else:
                import random
                percentage = random.randint(20, 40)
                remaining_percentage -= percentage
            
            name = participant_list[i] if i < len(participant_list) else f"화자 {i + 1}"
            speakers.append({
                "name": name,
                "percentage": round(percentage, 1),
                "duration": f"{int(percentage/100 * 5)}분",  # Assume 5min total
                "segments": 1
            })
        
        return sorted(speakers, key=lambda x: x["percentage"], reverse=True)

# Initialize service
audio_service = SimpleAudioService()

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "whisper_available": audio_service.whisper_available,
        "version": "minimal-1.0"
    }

@app.get("/", response_class=HTMLResponse)
async def get_index(request: Request):
    """Main page"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/api/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    meeting_title: str = Form(""),
    participants: str = Form("")
):
    """Process audio file"""
    try:
        # Read file
        file_content = await file.read()
        
        if not file_content:
            raise HTTPException(status_code=400, detail="Empty file")
        
        # Validate file
        validation = audio_service.validate_file(file_content, file.filename or "audio.wav")
        if not validation['valid']:
            raise HTTPException(status_code=400, detail=f"Validation failed: {validation['errors']}")
        
        # Process audio
        transcription = audio_service.simple_transcribe(file_content, file.filename or "audio.wav")
        speakers = audio_service.simple_speaker_analysis(transcription, participants)
        
        # Generate simple summary
        word_count = len(transcription.split())
        duration = f"{max(1, word_count // 50)}분"  # Rough estimate
        
        return {
            "success": True,
            "meeting_title": meeting_title or "제목 없음",
            "participants": [p.strip() for p in participants.split(",") if p.strip()],
            "duration": duration,
            "transcription": transcription,
            "speakers": speakers,
            "summary": f"회의가 진행되었으며 {len(speakers)}명이 참여했습니다.",
            "word_count": word_count,
            "num_speakers": len(speakers)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Processing error: {e}")
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")

if __name__ == "__main__":
    HOST = os.getenv("APP_HOST", "0.0.0.0")
    PORT = int(os.getenv("APP_PORT", 8000))
    DEBUG = os.getenv("DEBUG", "True").lower() in ("true", "1", "t")
    
    logger.info(f"Starting minimal STT server on {HOST}:{PORT}")
    uvicorn.run("app_minimal:app", host=HOST, port=PORT, reload=DEBUG)