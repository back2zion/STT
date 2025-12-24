#!/bin/bash
# 한국도로공사 STT 시스템 실행 스크립트

echo "🚀 한국도로공사 STT 시스템 v2.0 시작"
echo "=========================================="

# 가상환경 활성화 (있는 경우)
if [ -d "uv_venv" ]; then
    echo "📦 가상환경 활성화 중..."
    source uv_venv/bin/activate
fi

# 필요한 디렉토리 생성
mkdir -p logs app/static app/templates

echo "🔧 환경 설정 확인..."
if [ ! -f ".env" ]; then
    echo "⚠️  .env 파일이 없습니다. 기본 설정으로 실행합니다."
fi

echo "🧪 시스템 상태 확인..."
python -c "
try:
    import torch
    print('✅ PyTorch: 사용 가능')
except:
    print('❌ PyTorch: 설치 필요 (pip install torch)')

try:
    import whisper
    print('✅ Whisper: 사용 가능')
except:
    print('❌ Whisper: 설치 필요 (pip install openai-whisper)')

try:
    import fastapi
    print('✅ FastAPI: 사용 가능')
except:
    print('❌ FastAPI: 설치 필요 (pip install fastapi uvicorn)')
"

echo ""
echo "🌐 서버 시작 중..."
echo "   - URL: http://localhost:8000"
echo "   - Health Check: http://localhost:8000/health"
echo "   - 종료: Ctrl+C"
echo ""

# 서버 실행
python app_minimal.py