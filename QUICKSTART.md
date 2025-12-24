# Datastreams  STT System - Quick Start

## 🚀 빠른 시작

### 1. 실행 방법
```bash
# 간단 실행 (torch 없이도 동작)
python app_minimal.py

# 또는 실행 스크립트 사용
./run.sh
```

### 2. 웹 브라우저에서 접속
```
http://localhost:7000
```

### 3. API 테스트
```bash
# Health Check
curl http://localhost:7000/health

# 파일 업로드 테스트
curl -X POST -F "file=@test_audio.wav" \
     -F "meeting_title=테스트" \
     -F "participants=김철수,이영희" \
     http://localhost:7000/api/transcribe
```

## 📦 의존성 설치 (선택사항)

### 기본 패키지 (필수)
```bash
pip install fastapi uvicorn python-multipart python-dotenv jinja2 pydub
```

### AI 모델 (선택사항 - 실제 음성인식 필요시)
```bash
# Whisper 설치 (큰 용량)
pip install openai-whisper

# 또는 CPU 전용
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install openai-whisper
```

## 🔧 환경 설정

`.env` 파일에서 설정 가능:
- `WHISPER_MODEL`: tiny, base, small, medium, large
- `APP_PORT`: 서버 포트 (기본 8000)
- `DEBUG`: 디버그 모드 (True/False)

## ✅ 시스템 상태

- **Whisper 없이도 동작**: 시뮬레이션 모드로 실행
- **화자 분리**: 에너지 기반 분석 (pyannote 없이도 동작)
- **파일 크기 제한**: 10MB

## 📁 파일 구조

```
korea_highway_stt/
├── app_minimal.py    # 메인 실행 파일
├── app_new.py        # 전체 기능 버전
├── run.sh            # 실행 스크립트
├── requirements.txt  # 의존성 목록
├── .env             # 환경 설정
└── app/             # 모듈 디렉토리
    ├── templates/   # HTML 템플릿
    ├── models/      # AI 모델
    ├── services/    # 서비스 로직
    └── security/    # 보안 검증
```

## 🐛 문제 해결

### "No module named 'torch'" 오류
→ `app_minimal.py` 실행 (torch 없이 동작)

### 포트 사용 중 오류
→ `lsof -i :8000` 후 프로세스 종료

### 파일 업로드 실패
→ 파일 크기 10MB 이하, WAV/MP3/M4A/FLAC 형식만 지원

## 📞 지원

문제 발생 시 GitHub Issues 또는 팀 채널로 문의하세요.