"""
Datastreams STT System - Refactored Main Application
Secure, modular FastAPI application with speaker diarization
"""

import logging
import uvicorn
import os
import asyncio
from datetime import datetime
from pathlib import Path
from typing import List
from fastapi import FastAPI, Request, File, UploadFile, Form, WebSocket, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

# Import our modular components
from app.config import (
    APP_CONFIG, setup_logging, create_directories,
    STATIC_DIR, TEMPLATES_DIR, LOGS_DIR
)
from app.services.meeting_service import MeetingService
from app.services.audio_service import AudioService
from app.services.vector_service import VectorService

# Initialize logging and directories
setup_logging()
create_directories()
logger = logging.getLogger(__name__)

# Initialize services
meeting_service = MeetingService()
audio_service = AudioService()
vector_service = VectorService()

# FastAPI app configuration
app = FastAPI(
    title=APP_CONFIG["TITLE"],
    description="데이터스트림즈 음성 인식 및 화자 분리 시스템",
    version="2.0.0"
)

# Security middleware
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["*"]  # Configure appropriately for production
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Static files and templates
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Create output directory for TXT files
OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)

def save_transcription_to_txt(transcription: str, speakers: list, meeting_title: str) -> str:
    """Save transcription with speaker separation to TXT file"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"transcription_{timestamp}_{meeting_title.replace(' ', '_')}.txt"
    output_path = OUTPUT_DIR / filename
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(f"회의 제목: {meeting_title}\n")
        f.write(f"생성 시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"화자 수: {len(speakers)}\n")
        f.write("=" * 50 + "\n\n")
        
        # Write speaker information
        f.write("화자 정보:\n")
        for speaker in speakers:
            f.write(f"- {speaker['name']}: {speaker['percentage']}% ({speaker['duration_seconds']}초)\n")
        f.write("\n" + "=" * 50 + "\n\n")
        
        # Write full transcription
        f.write("전체 음성 인식 결과:\n")
        f.write(transcription)
        f.write("\n\n" + "=" * 50 + "\n\n")
        
        # Write speaker-separated segments (if available)
        if speakers and len(speakers) > 0:
            f.write("화자별 발화 구간:\n")
            for speaker in speakers:
                f.write(f"\n{speaker['name']}의 발화:\n")
                f.write("-" * 30 + "\n")
                if 'segments' in speaker and speaker['segments']:
                    for i, segment in enumerate(speaker['segments']):
                        start_time = segment.get('start', 0)
                        end_time = segment.get('end', 0)
                        f.write(f"구간 {i+1}: {start_time:.1f}초 ~ {end_time:.1f}초\n")
                        # Note: Individual segment transcription would require more complex implementation
                f.write(f"총 발화 시간: {speaker['duration_seconds']}초\n")
                f.write(f"발화 비율: {speaker['percentage']}%\n\n")
    
    return str(output_path)

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring"""
    try:
        service_status = meeting_service.get_service_status()
        return {
            "status": "healthy" if service_status["overall_ready"] else "degraded",
            "services": service_status,
            "version": "2.0.0"
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e)
        }

# Main page endpoint
@app.get("/", response_class=HTMLResponse)
async def get_index(request: Request):
    """Serve main application page"""
    try:
        return templates.TemplateResponse("index.html", {"request": request})
    except Exception as e:
        logger.error(f"Failed to serve main page: {e}")
        return HTMLResponse(
            content="<h1>서비스 일시 중단</h1><p>잠시 후 다시 시도해주세요.</p>",
            status_code=500
        )

# Global WebSocket connections for progress updates
active_connections = []

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def send_progress(self, message: str, progress: int):
        for connection in self.active_connections:
            try:
                await connection.send_json({
                    "type": "progress",
                    "message": message,
                    "progress": progress
                })
            except:
                # Remove dead connections
                self.active_connections.remove(connection)

manager = ConnectionManager()

# Audio transcription API with speaker diarization
@app.post("/api/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    meeting_title: str = Form(""),
    meeting_type: str = Form("general"),
    participants: str = Form("")
):
    """
    Process audio file with transcription and speaker diarization
    
    Security measures:
    - File validation
    - Size limits
    - MIME type checking
    - Secure temporary file handling
    """
    logger.info(f"Audio transcription request: {file.filename}")
    
    try:
        # Read file content
        file_content = await file.read()
        
        if not file_content:
            raise HTTPException(status_code=400, detail="Empty file uploaded")
        
        # Get event loop
        loop = asyncio.get_running_loop()
        
        # Thread-safe progress callback
        def progress_callback(message: str, progress: int):
            # Schedule the async task in the event loop from the thread
            asyncio.run_coroutine_threadsafe(
                manager.send_progress(message, progress), 
                loop
            )
        
        # Thread-safe text callback for progressive transcription
        def text_callback(text: str):
            asyncio.run_coroutine_threadsafe(
                manager.send_progress(text, -1), # Use special progress value for text updates
                loop
            )
        
        # Process audio in a separate thread to avoid blocking the event loop
        # Use functools.partial to pass keyword arguments
        import functools
        process_func = functools.partial(
            audio_service.process_audio,
            file_content=file_content,
            filename=file.filename or "audio.wav",
            participants=participants,
            progress_callback=progress_callback,
            text_callback=text_callback
        )
        
        audio_result = await loop.run_in_executor(None, process_func)
        
        if not audio_result.get("success", False):
            error_msg = audio_result.get("error", "Unknown audio processing error")
            logger.warning(f"Audio processing failed: {error_msg}")
            raise HTTPException(status_code=400, detail=error_msg)
        
        # Create meeting result structure
        result = {
            "success": True,
            "meeting_title": meeting_title or "음성 인식 결과",
            "meeting_type": meeting_type,
            "participants": participants.split(",") if participants else [],
            "transcription": audio_result.get("transcription", ""),
            "speakers": audio_result.get("speakers", []),
            "num_speakers": audio_result.get("num_speakers", 0),
            "duration": audio_result.get("duration", ""),
            "word_count": audio_result.get("word_count", 0),
            "diarization_method": audio_result.get("diarization_method", ""),
            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        # Save to TXT file
        try:
            output_file = save_transcription_to_txt(
                transcription=result["transcription"],
                speakers=result["speakers"],
                meeting_title=result["meeting_title"]
            )
            result["output_file"] = output_file
            logger.info(f"Transcription saved to: {output_file}")
        except Exception as e:
            logger.warning(f"Failed to save TXT file: {e}")
            result["output_file"] = None
        
        
        # Remove sensitive system information from response
        safe_result = {
            "success": True,
            "meeting_title": result.get("meeting_title", ""),
            "meeting_type": result.get("meeting_type", ""),
            "participants": result.get("participants", []),
            "duration": result.get("duration", ""),
            "timestamp": result.get("timestamp", ""),
            "transcription": result.get("transcription", ""),
            "speakers": result.get("speakers", []),
            "num_speakers": result.get("num_speakers", 0),
            "word_count": result.get("word_count", 0),
            "diarization_method": result.get("diarization_method", ""),
            "output_file": result.get("output_file", None)
        }
        
        return safe_result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Transcription API error: {e}")
        raise HTTPException(status_code=500, detail="서버 내부 오류가 발생했습니다.")

# Download TXT file endpoint
@app.get("/api/download/{filename}")
async def download_txt_file(filename: str):
    """Download generated TXT transcription file"""
    try:
        file_path = OUTPUT_DIR / filename
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="파일을 찾을 수 없습니다.")
        
        return FileResponse(
            path=str(file_path),
            media_type='text/plain',
            filename=filename,
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"File download error: {e}")
        raise HTTPException(status_code=500, detail="파일 다운로드 중 오류가 발생했습니다.")

# Knowledge base search API
@app.post("/api/search")
async def search_knowledge_base(
    request: Request
):
    """Search knowledge base for relevant documents"""
    try:
        body = await request.json()
        query = body.get("query", "").strip()
        
        if not query:
            raise HTTPException(status_code=400, detail="검색어를 입력해주세요.")
        
        if len(query) > 200:
            raise HTTPException(status_code=400, detail="검색어가 너무 길습니다.")
        
        # Search documents
        results = vector_service.search_documents(query, k=3)
        
        return {
            "success": True,
            "query": query,
            "results": results
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Knowledge base search error: {e}")
        raise HTTPException(status_code=500, detail="검색 중 오류가 발생했습니다.")

# WebSocket endpoint for progress updates
@app.websocket("/ws/progress")
async def websocket_progress(websocket: WebSocket):
    """WebSocket endpoint for real-time progress updates"""
    await manager.connect(websocket)
    logger.info("Progress WebSocket connection established")
    
    try:
        while True:
            # Keep connection alive
            await websocket.receive_text()
            
    except Exception as e:
        logger.error(f"Progress WebSocket error: {e}")
    finally:
        manager.disconnect(websocket)
        logger.info("Progress WebSocket connection closed")

# WebSocket endpoint for real-time audio streaming
@app.websocket("/ws/audio")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time audio processing
    Receives audio blobs, buffers them, and transcribes periodically
    """
    await websocket.accept()
    logger.info("Audio WebSocket connection established")
    
    # Get event loop for thread execution
    loop = asyncio.get_running_loop()
    
    try:
        buffer = bytearray()
        # Process every ~3 seconds of audio (assuming approx 32kbps mono opus/webm)
        # Threshold is size-based for simplicity: 3 sec * 32000 bits / 8 = ~12KB
        # But webm headers + overhead make it larger. Let's try 50KB chunks or time-based.
        # Simple size threshold:
        BUFFER_THRESHOLD = 50 * 1024  # 50KB
        
        while True:
            # Receive audio data
            data = await websocket.receive_bytes()
            
            # Check for end signal (empty bytes)
            if len(data) == 0:
                break
            
            # Accumulate audio chunks
            buffer.extend(data)
            
            # Process if buffer is large enough
            if len(buffer) >= BUFFER_THRESHOLD:
                # Create a copy of buffer to process
                chunk_to_process = bytes(buffer)
                buffer.clear() # Reset buffer
                
                # Transcribe in separate thread
                import functools
                process_func = functools.partial(
                    audio_service.transcribe_stream,
                    audio_bytes=chunk_to_process
                )
                
                # Run blocking transcription in thread pool
                transcription = await loop.run_in_executor(None, process_func)
                
                if transcription:
                    await websocket.send_json({
                        "type": "transcript",
                        "text": transcription
                    })
                
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": "실시간 처리가 중단되었습니다."
            })
        except:
            pass
    finally:
        logger.info("Audio WebSocket connection closed")

# Error handlers
@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    """Custom 404 handler"""
    return JSONResponse(
        status_code=404,
        content={"error": "요청한 페이지를 찾을 수 없습니다."}
    )

@app.exception_handler(500)
async def internal_error_handler(request: Request, exc):
    """Custom 500 handler"""
    logger.error(f"Internal server error: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "서버 내부 오류가 발생했습니다."}
    )

# Startup event
@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    logger.info("Starting Datastreams STT System v2.0")
    
    try:
        # Check service readiness
        service_status = meeting_service.get_service_status()
        
        if service_status["overall_ready"]:
            logger.info("All services ready")
        else:
            logger.warning("Some services not fully ready")
            logger.warning(f"Service status: {service_status}")
        
    except Exception as e:
        logger.error(f"Startup error: {e}")

# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down Datastreams STT System")

if __name__ == "__main__":
    # Run the application
    logger.info(f"Starting server on {APP_CONFIG['HOST']}:{APP_CONFIG['PORT']}")
    uvicorn.run(
        app,
        host=APP_CONFIG["HOST"],
        port=APP_CONFIG["PORT"],
        reload=False,  # Disable reload for compatibility
        log_level="info"
    )