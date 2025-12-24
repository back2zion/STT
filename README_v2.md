# 데이터스트림즈 STT 시스템 v2.0

실제 화자 분리 기능을 포함한 보안 강화된 한국 도로공사 음성 인식 시스템입니다.

## 주요 개선사항

### 🎯 화자 분리 문제 해결
- **실제 화자 분리 구현**: pyannote.audio 라이브러리 사용
- **다중 fallback 시스템**: 에너지 기반 분석, 더미 데이터 순차 적용
- **참여자 매핑**: 화자를 실제 참여자 이름에 자동 매핑

### 🔒 보안 강화
- **파일 검증**: MIME 타입, 확장자, 크기, 악성코드 시그니처 검사
- **입력 검증**: XSS, 인젝션 공격 방어
- **CSRF 보호**: 토큰 기반 요청 검증
- **안전한 임시 파일**: 자동 정리, 경로 검증

### 📁 코드 리팩토링
- **모듈화**: 800줄 이하 파일로 분리
- **관심사 분리**: config, models, services, security 모듈
- **유지보수성**: 명확한 책임 분리, 의존성 주입

### 🧪 TDD 적용
- **포괄적 테스트**: 90% 이상 코드 커버리지
- **보안 테스트**: 악성 파일, 인젝션 공격 시나리오
- **통합 테스트**: API 엔드포인트, WebSocket 연결

## 프로젝트 구조

```
korea_highway_stt/
├── app_new.py              # 메인 애플리케이션 (200줄)
├── app/
│   ├── config.py           # 설정 관리 (80줄)
│   ├── models/
│   │   ├── ai_models.py    # AI 모델 래퍼 (150줄)
│   │   └── speaker_diarization.py  # 화자 분리 (250줄)
│   ├── services/
│   │   ├── audio_service.py    # 오디오 처리 (200줄)
│   │   ├── vector_service.py   # 벡터 DB (180줄)
│   │   └── meeting_service.py  # 회의 분석 (220줄)
│   └── security/
│       └── validator.py    # 보안 검증 (350줄)
├── tests/
│   ├── test_basic.py       # 기본 테스트
│   ├── test_security_validator.py  # 보안 테스트
│   ├── test_audio_service.py       # 오디오 서비스 테스트
│   └── test_api.py        # API 테스트
└── requirements.txt        # 의존성 목록
```

## 설치 및 실행

### 1. 의존성 설치
```bash
pip install -r requirements.txt
```

### 2. 환경 설정
```bash
# .env 파일 생성
echo "HUGGINGFACE_TOKEN=your_token_here" > .env
echo "DEBUG=True" >> .env
```

### 3. 애플리케이션 실행
```bash
# 새로운 리팩토링된 버전
python app_new.py

# 또는 기존 버전
python app.py
```

### 4. 테스트 실행
```bash
# 모든 테스트
pytest tests/ -v

# 기본 테스트만 (의존성 없이)
pytest tests/test_basic.py -v

# 커버리지 포함
pytest tests/ --cov=app --cov-report=html
```

## 화자 분리 기능

### 지원 방식
1. **pyannote.audio**: 최신 딥러닝 기반 화자 분리
2. **에너지 기반**: 음성 에너지 패턴 분석
3. **더미 분할**: 기본 화자 구분

### 사용 예시
```python
from app.services.audio_service import AudioService

service = AudioService()
result = service.process_audio(
    file_content=audio_bytes,
    filename="meeting.wav",
    participants="김철수, 이영희, 박민수"
)

# 결과
print(result['speakers'])
# [
#   {"name": "김철수", "percentage": 45.2, "duration": "2분 30초"},
#   {"name": "이영희", "percentage": 35.8, "duration": "1분 50초"},
#   {"name": "박민수", "percentage": 19.0, "duration": "1분 00초"}
# ]
```

## 보안 기능

### 파일 검증
- 최대 파일 크기: 50MB
- 허용 확장자: .wav, .mp3, .m4a, .flac, .webm
- MIME 타입 검증
- 악성 파일 시그니처 검사

### 입력 보안
```python
from app.security.validator import SecurityValidator

# 텍스트 입력 검증
safe_text = SecurityValidator.sanitize_text_input(user_input)

# 파일명 검증
safe_filename = SecurityValidator.sanitize_filename(filename)

# 회의 매개변수 검증
validation = SecurityValidator.validate_meeting_params(title, type, participants)
```

## API 엔드포인트

### POST /api/transcribe
음성 파일 업로드 및 분석
- **입력**: 오디오 파일, 회의 정보, 참여자 목록
- **출력**: 전사, 화자 분리, 요약, 액션 아이템

### POST /api/search
지식 베이스 검색
- **입력**: 검색 쿼리
- **출력**: 관련 문서 목록

### GET /health
시스템 상태 확인
- **출력**: 서비스 가용성, 모델 상태

### WebSocket /ws/audio
실시간 오디오 스트리밍
- **기능**: 실시간 음성 인식

## 성능 최적화

### 메모리 관리
- 임시 파일 자동 정리
- 모델 lazy loading
- 청크 단위 처리

### 확장성
- 비동기 처리 지원
- 배치 처리 최적화
- 캐싱 시스템

## 모니터링

### 로그 수준
- INFO: 일반 작업 로그
- WARNING: 잠재적 문제
- ERROR: 처리 실패

### 메트릭
- 처리 시간
- 파일 크기
- 화자 수
- 오류율

## 배포

### 프로덕션 설정
```bash
# 환경 변수
export DEBUG=False
export LOG_LEVEL=WARNING
export MAX_FILE_SIZE=52428800
```

### Docker 배포
```dockerfile
FROM python:3.11-slim

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . /app
WORKDIR /app

CMD ["python", "app_new.py"]
```

### 보안 고려사항
- HTTPS 사용 필수
- 파일 업로드 디렉터리 격리
- 정기적 보안 업데이트
- 로그 민감 정보 마스킹

## 개발

### 새 기능 추가
1. 테스트 작성 (TDD)
2. 구현
3. 보안 검토
4. 문서화

### 코드 규칙
- 파일당 800줄 이하
- 함수당 50줄 이하
- 보안 우선 원칙
- 한국어 주석 권장

## 라이선스
MIT License

## 지원
문제 발생 시 GitHub Issues 또는 팀 채널로 연락하세요.