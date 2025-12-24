# 한국도로공사 STT 민원 시스템

한국도로공사 고객 서비스를 위한 음성 인식(STT) 및 AI 응답 시스템입니다.

## 🚀 빠른 시작

### 1. 가상환경 활성화
```bash
source uv_venv/bin/activate
```

### 2. 서버 실행
```bash
python app.py
```

### 3. 브라우저 접속
```
http://localhost:7000
```

## 📋 시스템 요구사항

- Python 3.10+
- CUDA 지원 GPU (선택사항)
- 8GB+ RAM
- 10GB+ 디스크 공간 (모델 저장용)

## 🛠️ 설치 방법

### 1. 저장소 클론
```bash
git clone [repository-url]
cd korea_highway_stt
```

### 2. UV 가상환경 생성 (기존 환경이 없는 경우)
```bash
# UV 설치 (없는 경우)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 가상환경 생성
uv venv uv_venv --python 3.10

# 가상환경 활성화
source uv_venv/bin/activate
```

### 3. 의존성 설치
```bash
# UV 사용 (빠름)
uv pip install -r requirements.txt

# 또는 일반 pip
pip install -r requirements.txt
```

### 4. 환경 변수 설정
`.env` 파일이 이미 설정되어 있습니다:
```env
APP_HOST=0.0.0.0
APP_PORT=7000
DEBUG=False
WHISPER_MODEL=large-v3
EMBEDDING_MODEL=BM-K/KoSentenceBERT-ETRI
DEVICE=cuda  # GPU 없으면 'cpu'로 변경
```

## 🎯 주요 기능

### 1. 음성 인식 (STT)
- **Whisper large-v3** 모델 사용
- 한국어 음성을 텍스트로 변환
- 실시간 스트리밍 지원

### 2. AI 응답 시스템
- **한국어 임베딩** (KoSentenceBERT-ETRI)
- **ChromaDB** 벡터 데이터베이스
- 도로공사 관련 문서 기반 응답 생성

### 3. 민원 카테고리
- 일반민원
- 통행료문의
- 하이패스문의
- 도로상태문의
- 휴게소문의
- 사고/긴급상황

## 📁 프로젝트 구조

```
korea_highway_stt/
├── app.py                 # 메인 애플리케이션
├── app_simple.py          # 간단한 테스트 서버
├── requirements.txt       # Python 패키지 목록
├── .env                   # 환경 변수 설정
├── uv_venv/              # UV 가상환경
├── app/
│   ├── models/           # AI 모델 저장 디렉토리
│   ├── static/           # 정적 파일 (CSS, JS)
│   └── templates/        # HTML 템플릿
│       ├── index.html
│       ├── index_new.html
│       └── meeting_index.html
├── data/
│   ├── docs/             # 지식베이스 문서
│   │   ├── emergency_guide.md
│   │   ├── hipass_info.md
│   │   └── toll_info.md
│   └── vector_db/        # ChromaDB 벡터 저장소
└── logs/                 # 애플리케이션 로그
    └── app.log
```

## 🔧 개발 모드

### 디버그 모드 활성화
`.env` 파일에서:
```env
DEBUG=True  # 자동 리로드 활성화
```

### 간단한 테스트 서버
```bash
python app_simple.py
```

### 테스트 페이지
```bash
python test_simple.py
# http://localhost:8000 접속
```

## 📡 API 엔드포인트

### 1. 메인 페이지
- **GET** `/`
- 웹 인터페이스 제공

### 2. 음성 인식 API
- **POST** `/api/transcribe`
- 오디오 파일을 텍스트로 변환
- Request: `multipart/form-data`
  - `file`: 오디오 파일
  - `meeting_title`: 제목
  - `meeting_type`: 유형
  - `participants`: 참가자 목록

### 3. WebSocket (실시간 스트리밍)
- **WebSocket** `/ws/audio`
- 실시간 음성 스트리밍 및 인식

## 🐛 문제 해결

### 1. CUDA/GPU 오류
`.env` 파일에서 DEVICE를 'cpu'로 변경:
```env
DEVICE=cpu
```

### 2. 메모리 부족
더 작은 Whisper 모델 사용:
```env
WHISPER_MODEL=medium  # 또는 small, base
```

### 3. 포트 충돌
`.env` 파일에서 포트 변경:
```env
APP_PORT=8000  # 다른 포트 번호
```

### 4. 가상환경 활성화 오류
```bash
# WSL/Linux
source uv_venv/bin/activate

# Windows CMD
uv_venv\Scripts\activate.bat

# Windows PowerShell
uv_venv\Scripts\Activate.ps1
```

## 📊 성능 최적화

### GPU 사용 (권장)
- NVIDIA GPU + CUDA 11.8+
- 최소 4GB VRAM

### CPU 모드
- 최소 8GB RAM
- 처리 속도 느림

### 모델 크기별 성능
| 모델 | VRAM | 정확도 | 속도 |
|------|------|--------|------|
| tiny | 1GB | 낮음 | 매우 빠름 |
| base | 1GB | 보통 | 빠름 |
| small | 2GB | 좋음 | 보통 |
| medium | 5GB | 매우 좋음 | 느림 |
| large-v3 | 10GB | 최고 | 매우 느림 |

## 📝 로그 확인

```bash
# 실시간 로그 모니터링
tail -f logs/app.log

# 최근 100줄 확인
tail -n 100 logs/app.log

# 에러만 확인
grep ERROR logs/app.log
```

## 🔐 보안 주의사항

⚠️ **프로덕션 배포 전 필수 작업:**
1. 파일 업로드 검증 구현
2. WebSocket 인증 추가
3. Rate Limiting 설정
4. CORS 정책 설정
5. HTTPS 적용
6. 입력값 검증 강화

## 📚 추가 문서

- [CLAUDE.md](./CLAUDE.md) - Claude AI 코드 가이드
- [reference.md](./reference.md) - 참고 문서

## 🤝 기여 방법

1. Fork the repository
2. Create your feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

## 📄 라이선스

[라이선스 정보 추가 필요]

## 🆘 지원

문제 발생 시:
- 이슈 생성: [GitHub Issues]
- 이메일: [support@example.com]