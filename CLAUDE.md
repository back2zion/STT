# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Datastreams STT (Speech-to-Text) complaint system built with FastAPI, Whisper, and LangChain. It provides a web interface for handling customer service inquiries for the Dastastreams using voice recognition and AI-powered responses.

## Commands

### Development Server
```bash
python app.py
```
This starts the FastAPI server with hot reload enabled (when DEBUG=True in .env).

### Install Dependencies
```bash
pip install -r requirements.txt
```

### Virtual Environment
The project uses a virtual environment. Activate it with:
```bash
# Windows
.venv\Scripts\activate
# or
venv\Scripts\activate
```

## Architecture

### Main Application (`app.py`)
- FastAPI application serving both API endpoints and web interface
- Whisper model for Korean speech-to-text transcription  
- HuggingFace embeddings for semantic search (KoSentenceBERT-ETRI model)
- ChromaDB vector store for document retrieval
- WebSocket support for real-time audio streaming

### Key Endpoints
- `GET /` - Main web interface (renders `app/templates/index.html`)
- `POST /api/transcribe` - Audio file transcription endpoint
- `WebSocket /ws/audio` - Real-time audio streaming for transcription

### Directory Structure
- `app/` - Application assets
  - `templates/` - HTML templates (Jinja2)
  - `static/` - Static files (CSS, JS, images)
  - `models/` - Model storage directory
- `data/` - Data storage
  - `docs/` - Document storage for knowledge base
  - `vector_db/` - ChromaDB vector database storage
- `logs/` - Application logs
- `.env` - Environment configuration

## Configuration

Environment variables (in `.env`):
- `APP_HOST` - Server host (default: 0.0.0.0)
- `APP_PORT` - Server port (default: 8000)
- `DEBUG` - Debug mode flag
- `WHISPER_MODEL` - Whisper model size (default: medium)
- `EMBEDDING_MODEL` - Korean embedding model (default: BM-K/KoSentenceBERT-ETRI)
- `DEVICE` - Computing device (cuda/cpu)
- `LOG_LEVEL` - Logging level
- `LOG_FILE` - Log file path

## Key Dependencies
- **FastAPI** - Web framework
- **Whisper** - OpenAI's speech recognition model
- **LangChain** - Document processing and vector search
- **ChromaDB** - Vector database
- **PyTorch** - Deep learning framework
- **Transformers** - NLP models
- **Pydub** - Audio processing

## Notes
- The system is designed for Korean language processing
- Uses GPU acceleration when available (CUDA)
- Includes a web-based interface with real-time transcription capabilities
- Vector database persists document embeddings for semantic search